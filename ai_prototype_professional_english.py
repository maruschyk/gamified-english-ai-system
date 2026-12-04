"""
Gamified Professional English Learning System — AI Answer Evaluator Prototype (v2.0)
Оновлений прототип (ПР-6 -> ПР-7 -> ПР-8):
Враховує рекомендації ПР-7:
1. Коректна обробка порожнього або некоректного вводу (Needs review / Invalid input замість Incorrect з conf=1.0).
2. Консервативний поріг автоприйняття (confidence >= 0.90 та наявність усіх ключових змістових ознак).
3. Передача неповних або коротких відповідей на перевірку викладачу (Human-in-the-Loop, DP-11).
"""

from dataclasses import dataclass, asdict
from typing import List, Dict, Optional
import json
import re


@dataclass
class EvaluationResult:
    topic: str
    score: int
    max_score: int
    category: str          # Correct | Partially correct | Incorrect | Needs review | Invalid input
    explanation: str
    confidence: float
    needs_teacher: bool
    decision_rule: str     # Auto-accept | Teacher review (HITL) | Reject / Retry input


KNOWLEDGE_BASE: Dict[str, Dict] = {
    "deployment": {
        "topic_keywords": ["deployment", "deploy", "production", "release"],
        "required_aspects": [
            ["release", "releasing", "deliver", "delivering", "rollout"],
            ["software", "application", "code", "system", "update"],
            ["production", "live", "server", "environment", "users"]
        ],
        "min_words": 5
    },
    "database": {
        "topic_keywords": ["database", "db", "sql", "storage"],
        "required_aspects": [
            ["store", "stores", "storing", "save", "keep"],
            ["organize", "organizes", "structure", "structured", "manage"],
            ["data", "information", "records"]
        ],
        "min_words": 5
    },
    "testing": {
        "topic_keywords": ["testing", "test", "qa", "quality assurance"],
        "required_aspects": [
            ["identify", "find", "detect", "catch", "prevent"],
            ["bug", "bugs", "error", "errors", "defect", "defects"],
            ["quality", "reliability", "software", "performance"]
        ],
        "min_words": 5
    },
    "security": {
        "topic_keywords": ["security", "cybersecurity", "protect", "authentication"],
        "required_aspects": [
            ["protect", "protects", "protection", "secure", "defense"],
            ["system", "systems", "data", "network", "application"],
            ["authentication", "password", "passwords", "access", "encryption"]
        ],
        "min_words": 5
    }
}


def detect_topic(question: str, answer: str) -> Optional[str]:
    combined = f"{question} {answer}".lower()
    for topic, data in KNOWLEDGE_BASE.items():
        if any(kw in combined for kw in data["topic_keywords"]):
            return topic
    return None


def evaluate_answer(question: str, answer: str) -> EvaluationResult:
    # 1. Валідація порожнього вводу (виправлення Тесту 10 із ПР-7)
    if answer is None or not answer.strip():
        return EvaluationResult(
            topic="Unknown",
            score=0,
            max_score=10,
            category="Invalid input",
            explanation="Відповідь порожня. Будь ласка, введіть текст відповіді або передайте випадок викладачу.",
            confidence=0.0,
            needs_teacher=True,
            decision_rule="Reject / Retry input (DP-11)"
        )

    clean_text = re.sub(r"[^a-zA-Z0-9\s'-]", " ", answer.lower()).strip()
    words = [w for w in clean_text.split() if w]

    # 2. Визначення теми
    topic = detect_topic(question, answer)
    if topic is None:
        return EvaluationResult(
            topic="Unknown",
            score=0,
            max_score=10,
            category="Needs review",
            explanation="Тему запитання не вдалося однозначно розпізнати. Передано викладачу (HITL).",
            confidence=0.45,
            needs_teacher=True,
            decision_rule="Teacher review (HITL)"
        )

    # 3. Перевірка мінімальної довжини відповіді
    min_words = KNOWLEDGE_BASE[topic]["min_words"]
    if len(words) < min_words:
        return EvaluationResult(
            topic=topic.capitalize(),
            score=0,
            max_score=10,
            category="Needs review",
            explanation=f"Відповідь занадто коротка ({len(words)} сл., мінімум {min_words}) для надійного автоматичного оцінювання.",
            confidence=0.55,
            needs_teacher=True,
            decision_rule="Teacher review (HITL)"
        )

    # 4. Пошук змістових аспектів
    aspects = KNOWLEDGE_BASE[topic]["required_aspects"]
    matched_aspects = 0
    for group in aspects:
        if any(term in words for term in group):
            matched_aspects += 1

    total_aspects = len(aspects)

    # 5. Застосування консервативних правил ПР-7
    if matched_aspects == total_aspects:
        return EvaluationResult(
            topic=topic.capitalize(),
            score=10,
            max_score=10,
            category="Correct",
            explanation="Відповідь повна, містить усі ключові змістові ознаки та відповідає професійному контексту.",
            confidence=0.95,
            needs_teacher=False,
            decision_rule="Auto-accept (conf >= 0.90)"
        )
    elif matched_aspects == 2:
        # Виправлення Тесту 9 із ПР-7: неповна відповідь отримує 6/10 і йде на підтвердження викладачу
        return EvaluationResult(
            topic=topic.capitalize(),
            score=6,
            max_score=10,
            category="Partially correct",
            explanation="Розкрито 2 з 3 ключових аспектів поняття. Рекомендовано уточнити контекст або середовище застосування.",
            confidence=0.78,
            needs_teacher=True,
            decision_rule="Teacher review (0.70 <= conf < 0.90)"
        )
    elif matched_aspects == 1:
        return EvaluationResult(
            topic=topic.capitalize(),
            score=4,
            max_score=10,
            category="Partially correct",
            explanation="Згадано лише один базовий аспект терміна. Потрібне детальніше пояснення.",
            confidence=0.74,
            needs_teacher=True,
            decision_rule="Teacher review (0.70 <= conf < 0.90)"
        )
    else:
        return EvaluationResult(
            topic=topic.capitalize(),
            score=0,
            max_score=10,
            category="Incorrect",
            explanation="Відповідь не містить змістових ознак, що відповідають заданому IT-терміну.",
            confidence=0.91,
            needs_teacher=False,
            decision_rule="Auto-accept (conf >= 0.90)"
        )


if __name__ == "__main__":
    test_suite = [
        ("What is deployment?", "Deployment is the process of releasing software to a production environment."),
        ("What is a database?", "A database stores and organizes application data."),
        ("Why is testing important?", "Testing helps identify bugs and improve software quality."),
        ("What is security?", "Security protects systems through authentication and strong passwords."),
        ("What is deployment?", "The team discusses colors and draws interface sketches."),
        ("What is a database?", "A database stores."),
        ("What is deployment?", "Yes."),
        ("Describe UI design.", "It should be simple and clear."),
        ("What is deployment?", "Deployment releases an application."),
        ("Why is testing important?", "")
    ]

    results = []
    for idx, (q, ans) in enumerate(test_suite, 1):
        res = evaluate_answer(q, ans)
        results.append({"test_id": idx, "question": q, "answer": ans, **asdict(res)})
        print(f"Test {idx:02d} | {res.category:<17} | Score: {res.score:2d}/10 | Conf: {res.confidence:.2f} | HITL: {res.needs_teacher}")

    with open("test_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
