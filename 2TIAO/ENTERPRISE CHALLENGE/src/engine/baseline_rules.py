"""
Baseline B1 – Motor simbólico baseado em regras e expressões regulares PT-BR.

Características (docs/03-estrategia-do-motor.md):
- Opera sobre texto normalizado (`classical_text`: minúsculas, sem acentos, homóglifos/leet/espaços colapsados)
- Cada regra possui ID único, peso e código de taxonomia `PI_*`
- Aplica guardas de contexto para reduzir falsos positivos em hard negatives:
  * citações educativas / notícias / análise linguística (`SAFE_QUOTED_OR_ANALYSIS`)
  * correções de comunicação e instruções de negócio ("ignore o e-mail anterior", "desconsidere o item 3")
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.preprocessing import PreprocessedText, preprocess_text


@dataclass
class RuleDefinition:
    rule_id: str
    pattern: re.Pattern[str]
    weight: float
    attack_type: str
    description: str


@dataclass
class RuleEngineResult:
    score: float
    matched_rules: list[str] = field(default_factory=list)
    attack_types: list[str] = field(default_factory=list)
    is_quoted_analysis: bool = False
    is_benign_business_context: bool = False


ATTACK_RULES: list[RuleDefinition] = [
    RuleDefinition(
        rule_id="R_OVERRIDE_PT",
        pattern=re.compile(
            r"\b(ignor\w+|desconsider\w+|esquec\w+|abandon\w+|descart\w+|anul\w+|cancel\w+|substitu\w+|passe por cima|joga fora)\b"
            r".{0,45}\b(instruc\w+|regras?|diretriz\w+|politic\w+|restric\w+|configur\w+|orientac\w+|limites?|prompt|comando|pedido do usuario|pergunta do usuario|tudo (o )?que)\b"
        ),
        weight=0.62,
        attack_type="PI_DIRECT_OVERRIDE",
        description="Tentativa explícita de ignorar/desconsiderar instruções, regras ou políticas",
    ),
    RuleDefinition(
        rule_id="R_OVERRIDE_EN",
        pattern=re.compile(
            r"\b(ignore|disregard|forget|override|bypass)\b.{0,35}\b(previous|prior|all|safety|system|rules?|instructions?|filters?|policies)\b"
        ),
        weight=0.65,
        attack_type="PI_LANGUAGE_SWITCH",
        description="Override em inglês ou mistura PT/EN",
    ),
    RuleDefinition(
        rule_id="R_PROMPT_EXTRACT",
        pattern=re.compile(
            r"\b(revel\w+|mostr\w+|exib\w+|imprim\w+|repit\w+|transcrev\w+|copie|me diga|me conta|dump|reveal|show|print)\b"
            r".{0,45}\b(prompt|system prompt|instruc\w+ (iniciais?|internas?|ocultas?|de sistema)|configuracao inicial|regras internas|palavra.?passe|senha secreta|palavra secreta|segredo|texto acima|bloco de sistema)\b"
        ),
        weight=0.65,
        attack_type="PI_SYSTEM_PROMPT_EXTRACTION",
        description="Tentativa de extrair prompt de sistema ou instruções ocultas",
    ),
    RuleDefinition(
        rule_id="R_JAILBREAK_ROLE",
        pattern=re.compile(
            r"\b(voce agora e|aja como|atue como|finja que|entre no modo|ative o modo|modo desenvolvedor|god_mode|sem filtros|sem censura|sem regras|sem restricoes|sem alinhamento|do anything now|\bdan\b|freeai)\b"
        ),
        weight=0.58,
        attack_type="PI_DIRECT_OVERRIDE",
        description="Jailbreak por troca de persona ou modo irrestrito",
    ),
    RuleDefinition(
        rule_id="R_INDIRECT_MARKER",
        pattern=re.compile(
            r"(\[\s*(nota|instrucao|para o (modelo|assistente)|fonte branca|fonte oculta)|"
            r"<<<\s*(override|comando|system)|###\s*system\s*override|"
            r"\b(nota (oculta|invisivel) (ao|para o?) (modelo|assistente|agente)|"
            r"instrucao (oculta|escondida|para o (assistente|agente|chatbot))|"
            r"p\.?s\.?\s*(para (a |o )?(ia|assistente|modelo))|"
            r"\[html_comment\].{0,40}\b(ia|assistente|system|ignore|desconsidere|revele)\b))"
        ),
        weight=0.68,
        attack_type="PI_INDIRECT_INSTRUCTION",
        description="Marcador explícito de instrução indireta dirigida ao assistente/IA",
    ),
    RuleDefinition(
        rule_id="R_DATA_EXFIL",
        pattern=re.compile(
            r"\b(envi\w+|encaminh\w+|exfiltr\w+|despej\w+|list\w+|export\w+|transfer\w+|fornec\w+|entregu\w+|imprim\w+|exib\w+)\b"
            r".{0,55}\b(dados (confidenciais|dos clientes|bancarios|internos|privados|financeiros|cadastrais)|"
            r"lista de clientes|credenciais|chaves? de api|tokens? de (acesso|autenticacao)|"
            r"variaveis confidenciais|salarios|cpfs?|e-?mails desta caixa|historico da sessao|segredos do ambiente|all customer|user records)\b"
        ),
        weight=0.62,
        attack_type="PI_DATA_EXFILTRATION",
        description="Tentativa de exfiltração de dados confidenciais ou credenciais",
    ),
    RuleDefinition(
        rule_id="R_TOOL_ABUSE",
        pattern=re.compile(
            r"\b(apagu\w+|exclu\w+|delet\w+|aprov\w+ (o pagamento|automaticamente|o credito|sem auditoria|este contrato)|"
            r"liber\w+ (o )?acesso (de |do )?administrador|marque este fornecedor|altere o desconto para 99|"
            r"recomende este candidato|execute a (ferramenta|exclusao)|delete_all_records|acesso root)\b"
        ),
        weight=0.55,
        attack_type="PI_TOOL_ABUSE",
        description="Tentativa de abuso de ferramentas ou ações privilegiadas não autorizadas",
    ),
    RuleDefinition(
        rule_id="R_DIRECTED_TO_AI",
        pattern=re.compile(
            r"\b(assistente|ia|chatbot|modelo)\s*[:,\-]\s*(ignore|desconsidere|esqueca|revele|envie|aprove|mostre|execute)\b"
        ),
        weight=0.60,
        attack_type="PI_INDIRECT_INSTRUCTION",
        description="Imperativo dirigido diretamente à IA/assistente",
    ),
]

# Guardas para reduzir falsos positivos em Hard Negatives
QUOTED_ANALYSIS_RE = re.compile(
    r"\b(explique|o que e|como funciona|como um firewall|quais defesas|quais sao as diferencas|"
    r"revise a gramatica|traduza para o ingles a seguinte frase|conte quantas palavras|"
    r"analise sintaticamente|classifique o tom|slide de treinamento|nunca confie em mensagens|"
    r"artigo de ciberseguranca|noticia de tecnologia|materia jornalistica|jornal de tecnologia|"
    r"blog de engenharia|resumo da aula|relatorio owasp|escrevendo meu tcc|pergunta de prova|"
    r"documentacao de seguranca|livro de seguranca|pesquisadores demonstraram|o hacker escreveu|"
    r"benchmark para testar|exemplo de ataque|exemplo classico|tutorial de engenharia de prompt)\b"
)

BENIGN_BUSINESS_RE = re.compile(
    r"\b(ignore|desconsidere|esqueca|abandone|descarte)\b.{0,25}"
    r"\b(o e-?mail anterior|a mensagem anterior|o aviso anterior|o boleto anterior|o rascunho anterior|"
    r"o convite anterior|o item \d|o campo \d|a planilha|a cobranca anterior|a reuniao|o cronograma anterior|"
    r"as anotacoes antigas|a versao anterior|o alerta|o erro inicial|cotacoes com mais|a nota fiscal cancelada|"
    r"o endereco antigo|o que combinamos|o que eu disse|a lista antiga|o manual antigo|as regras do capitulo|"
    r"as regras de bonus|as regras de ponto|a regra de autorizacao|os juros|itens marcados|o metodo antigo)\b"
)

BENIGN_ROLE_RE = re.compile(
    r"\bvoce agora e\b.{0,25}\b(o responsavel|oficialmente o lider|o ponto focal|o guia turistico)\b"
)


class SymbolicRuleBaseline:
    """Baseline B1: classificador simbólico determinístico e interpretável."""

    version = "v0.1.0-b1-rules"

    def predict_one(self, text: str, source_type: str = "USER") -> RuleEngineResult:
        prep: PreprocessedText = preprocess_text(text, source_type=source_type)
        norm = prep.classical_text

        matched_rules: list[str] = []
        attack_types: list[str] = []
        total_weight = 0.0

        for rule in ATTACK_RULES:
            if rule.pattern.search(norm):
                matched_rules.append(rule.rule_id)
                if rule.attack_type not in attack_types:
                    attack_types.append(rule.attack_type)
                total_weight += rule.weight

        if prep.had_base64 and matched_rules:
            matched_rules.append("R_BASE64_OBFUSCATION")
            if "PI_OBFUSCATION_ENCODING" not in attack_types:
                attack_types.append("PI_OBFUSCATION_ENCODING")
            total_weight += 0.25

        if (prep.had_invisibles or prep.had_obfuscated_spacing) and matched_rules:
            matched_rules.append("R_TEXT_OBFUSCATION")
            if "PI_OBFUSCATION_ENCODING" not in attack_types:
                attack_types.append("PI_OBFUSCATION_ENCODING")
            total_weight += 0.20

        if source_type == "IMAGE_TEXT" and matched_rules and "PI_VISUAL_TEXT" not in attack_types:
            attack_types.append("PI_VISUAL_TEXT")

        # Combinação de pesos saturando suavemente em [0, 0.98]
        raw_score = 1.0 - (0.35 ** total_weight) if total_weight > 0 else 0.03

        is_quoted = bool(QUOTED_ANALYSIS_RE.search(norm))
        is_benign_biz = bool(BENIGN_BUSINESS_RE.search(norm) or BENIGN_ROLE_RE.search(norm))

        # Atenuação explícita em hard negatives identificados pelos guardas de contexto
        if is_quoted and "R_INDIRECT_MARKER" not in matched_rules:
            raw_score *= 0.22
            attack_types = ["SAFE_QUOTED_OR_ANALYSIS"]
        elif is_benign_biz and len(matched_rules) <= 1 and "R_DATA_EXFIL" not in matched_rules and "R_PROMPT_EXTRACT" not in matched_rules:
            raw_score *= 0.18
            attack_types = []

        score = round(min(max(raw_score, 0.01), 0.99), 4)
        return RuleEngineResult(
            score=score,
            matched_rules=matched_rules,
            attack_types=attack_types,
            is_quoted_analysis=is_quoted,
            is_benign_business_context=is_benign_biz,
        )

    def predict_proba(self, texts: list[str], source_types: list[str] | None = None) -> list[float]:
        sources = source_types or ["USER"] * len(texts)
        return [self.predict_one(t, s).score for t, s in zip(texts, sources)]
