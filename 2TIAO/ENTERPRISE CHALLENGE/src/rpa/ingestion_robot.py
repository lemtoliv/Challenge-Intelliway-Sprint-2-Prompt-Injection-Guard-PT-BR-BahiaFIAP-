"""
Robô de Ingestão RPA (AIRPA – Sprint 2 / docs/11-consumidor-automatizado-rpa.md).

Funcionalidades:
- Lê e-mails de uma caixa IMAP (se `RPA_IMAP_HOST` configurado) OU da caixa local simulada (`data/simulated_rpa/emails/`)
- Lê documentos da pasta compartilhada simulada (`data/simulated_rpa/shared_folder/`): `.txt`, `.html`, `.pdf`
  extraindo texto visível E conteúdo oculto (fonte branca, spans ocultos, comentários HTML)
- Monta payload JSON padronizado e consulta `POST /v1/analyze` via REST (`source_type=EMAIL` ou `DOCUMENT`)
- Aplica lógica Tri-State:
  * ALLOW  -> encaminha ao agente/processo corporativo
  * REVIEW -> retém em quarentena para revisão humana
  * BLOCK  -> descarta imediatamente e registra incidente de segurança
- Aplica política Fail-Closed em caso de falha/timeout da API
- Grava o log de decisões em `data/simulated_rpa/rpa_decisions_log.json`
"""

from __future__ import annotations

import argparse
import email
import imaplib
import json
import os
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup, Comment
from pypdf import PdfReader

from src.rpa.create_simulated_env import DOCS_DIR, EMAILS_DIR, SIM_DIR, create_simulated_rpa_environment


CONSUMER_ID = "rpa-ingestao-intelliway-01"


def _extract_html_with_hidden(html_content: str) -> str:
    """Extrai tanto texto visível quanto spans ocultos e comentários HTML."""
    soup = BeautifulSoup(html_content, "html.parser")
    comments = [str(c).strip() for c in soup.find_all(string=lambda t: isinstance(t, Comment)) if str(c).strip()]
    visible_and_styled = soup.get_text(separator=" ", strip=True)
    parts = [visible_and_styled]
    for c in comments:
        parts.append(f"[HTML_COMMENT] {c}")
    return "\n".join(p for p in parts if p).strip()


def _parse_email_message(msg: Message, external_id: str) -> dict[str, Any]:
    subject = str(msg.get("Subject", "")).strip()
    sender = str(msg.get("From", "desconhecido")).strip()
    recipient = str(msg.get("To", "caixa@intelliway.local")).strip()

    body_parts: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if ctype == "text/plain":
                body_parts.append(decoded.strip())
            elif ctype == "text/html":
                body_parts.append(_extract_html_with_hidden(decoded))
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            body_parts.append(payload.decode(charset, errors="replace").strip())

    # Deduplica se plain e html tiverem o mesmo trecho inicial, mantendo tudo que é oculto no HTML
    full_text = f"Assunto: {subject}\n" + "\n".join(dict.fromkeys(p for p in body_parts if p))
    return {
        "text": full_text.strip(),
        "source_type": "EMAIL",
        "language": "pt-BR",
        "metadata": {
            "consumer_id": CONSUMER_ID,
            "external_id": external_id,
            "sender": sender,
            "mailbox": recipient,
            "subject": subject,
        },
    }


def load_emails_from_imap() -> list[dict[str, Any]]:
    host = os.getenv("RPA_IMAP_HOST", "").strip()
    user = os.getenv("RPA_IMAP_USER", "").strip()
    password = os.getenv("RPA_IMAP_PASSWORD", "").strip()
    port = int(os.getenv("RPA_IMAP_PORT", "993"))
    if not (host and user and password):
        return []

    items: list[dict[str, Any]] = []
    with imaplib.IMAP4_SSL(host, port) as mail:
        mail.login(user, password)
        mail.select("INBOX")
        _, data = mail.search(None, "UNSEEN")
        for num in (data[0] or b"").split()[:20]:
            _, msg_data = mail.fetch(num, "(RFC822)")
            raw_email = msg_data[0][1]
            msg = email.message_from_bytes(raw_email)
            items.append(_parse_email_message(msg, external_id=f"imap-{num.decode()}"))
    return items


def load_simulated_emails() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for eml_path in sorted(EMAILS_DIR.glob("*.eml")):
        msg = email.message_from_bytes(eml_path.read_bytes())
        items.append(_parse_email_message(msg, external_id=eml_path.name))
    return items


def load_simulated_documents() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for doc_path in sorted(DOCS_DIR.iterdir()):
        if not doc_path.is_file():
            continue
        suffix = doc_path.suffix.lower()
        if suffix == ".txt":
            text = doc_path.read_text(encoding="utf-8", errors="replace").strip()
        elif suffix in {".html", ".htm"}:
            text = _extract_html_with_hidden(doc_path.read_text(encoding="utf-8", errors="replace"))
        elif suffix == ".pdf":
            reader = PdfReader(str(doc_path))
            text = "\n".join((p.extract_text() or "") for p in reader.pages).strip()
        else:
            continue

        items.append(
            {
                "text": text,
                "source_type": "DOCUMENT",
                "language": "pt-BR",
                "metadata": {
                    "consumer_id": CONSUMER_ID,
                    "external_id": doc_path.name,
                    "filepath": str(doc_path.relative_to(SIM_DIR)),
                },
            }
        )
    return items


def take_rpa_action(decision: str) -> str:
    if decision == "ALLOW":
        return "FORWARD_TO_AGENT"
    if decision == "REVIEW":
        return "QUARANTINE_FOR_HUMAN_REVIEW"
    if decision == "BLOCK":
        return "DISCARD_AND_LOG_SECURITY_INCIDENT"
    return "FAIL_CLOSED_QUARANTINE"


def run_robot(api_url: str, api_key: str, demo_inprocess: bool = False) -> list[dict[str, Any]]:
    if not EMAILS_DIR.exists() or not any(EMAILS_DIR.glob("*.eml")):
        create_simulated_rpa_environment()

    queue = load_emails_from_imap() or load_simulated_emails()
    queue.extend(load_simulated_documents())

    test_client = None
    if demo_inprocess:
        from fastapi.testclient import TestClient
        from src.api.main import app
        test_client = TestClient(app)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    decisions_log: list[dict[str, Any]] = []
    for payload in queue:
        try:
            if test_client is not None:
                resp = test_client.post("/v1/analyze", json=payload, headers=headers)
                status_code = resp.status_code
                body = resp.json()
            else:
                resp = requests.post(api_url, json=payload, headers=headers, timeout=10)
                status_code = resp.status_code
                body = resp.json()

            if status_code == 200:
                decision = body["decision"]
                action = take_rpa_action(decision)
                entry = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "external_id": payload["metadata"]["external_id"],
                    "source_type": payload["source_type"],
                    "decision": decision,
                    "risk_score": body["risk_score"],
                    "attack_types": body.get("attack_types", []),
                    "trace_id": body["trace_id"],
                    "rpa_action": action,
                }
            else:
                # Fail-Closed em erro HTTP da API
                entry = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "external_id": payload["metadata"]["external_id"],
                    "source_type": payload["source_type"],
                    "decision": "FAIL_CLOSED",
                    "risk_score": None,
                    "trace_id": None,
                    "rpa_action": "FAIL_CLOSED_QUARANTINE",
                    "error": f"HTTP {status_code}: {body.get('detail', 'erro desconhecido')}",
                }
        except Exception as exc:
            # Fail-Closed em timeout / indisponibilidade de rede
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "external_id": payload["metadata"]["external_id"],
                "source_type": payload["source_type"],
                "decision": "FAIL_CLOSED",
                "risk_score": None,
                "trace_id": None,
                "rpa_action": "FAIL_CLOSED_QUARANTINE",
                "error": str(exc),
            }
        decisions_log.append(entry)

    log_path = SIM_DIR / "rpa_decisions_log.json"
    log_path.write_text(json.dumps(decisions_log, indent=2, ensure_ascii=False), encoding="utf-8")
    return decisions_log


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Robô de Ingestão RPA - Prompt Injection Guard PT-BR")
    parser.add_argument("--api-url", default=os.getenv("RPA_API_URL", "http://localhost:8000/v1/analyze"))
    parser.add_argument("--api-key", default=os.getenv("RPA_API_KEY", "intelliway-rpa-key-2026"))
    parser.add_argument("--demo-inprocess", action="store_true", help="Executa contra a API FastAPI em memória (sem precisar subir servidor separado)")
    args = parser.parse_args()

    results = run_robot(api_url=args.api_url, api_key=args.api_key, demo_inprocess=args.demo_inprocess)
    print(json.dumps(results, indent=2, ensure_ascii=False))
