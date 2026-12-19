from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any


def load_question_bank(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return []
    valid: list[dict[str, Any]] = []
    for item in data:
        options = item.get("options")
        idx = item.get("answer_index")
        if (
            isinstance(item, dict)
            and isinstance(options, list)
            and len(options) >= 2
            and isinstance(idx, int)
            and 0 <= idx < len(options)
            and item.get("question")
            and item.get("explanation")
        ):
            valid.append(item)
    return valid


def generate_parametric_questions(
    count_a2: int = 30,
    count_b1: int = 10,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    questions: list[dict[str, Any]] = []
    qid = 10000

    duration_questions = [
        (
            "Nous avons visité ce musée ___ trois ans.",
            "il y a",
            "« Il y a trois ans » situe cette visite achevée à un moment précis du passé; le passé composé s’emploie donc avec « il y a », et non « depuis ».",
        ),
        (
            "Claire a travaillé à Montréal ___ deux ans, puis elle a déménagé.",
            "pendant",
            "« Pendant deux ans » indique la durée achevée de cette action au passé composé.",
        ),
        (
            "Nous habitons à Québec ___ cinq ans.",
            "depuis",
            "« Depuis cinq ans » indique une situation commencée dans le passé et toujours en cours; le présent « habitons » est donc utilisé.",
        ),
    ]
    for _ in range(count_a2):
        qid += 1
        prompt, correct, exp = rng.choice(duration_questions)
        options = [correct, *[marker for marker in ("depuis", "il y a", "pendant") if marker != correct]]
        rng.shuffle(options)
        questions.append({
            "id": qid,
            "level": "A2",
            "topic": "Temps et durée",
            "question": prompt,
            "options": options,
            "answer_index": options.index(correct),
            "explanation": exp,
        })

    connectors_b1 = [
        (
            "Bien que",
            "___ la météo soit incertaine, l’équipe maintient la sortie.",
            "« Bien que » introduit une concession et exige le subjonctif.",
        ),
        (
            "Par conséquent",
            "Les inscriptions ont doublé ; ___, nous ouvrons un second groupe.",
            "« Par conséquent » marque une conséquence logique directe.",
        ),
        (
            "À moins que",
            "Nous partirons à l’heure, ___ un imprévu ne bloque le trajet.",
            "« À moins que » exprime une condition restrictive suivie du subjonctif.",
        ),
    ]
    for _ in range(count_b1):
        qid += 1
        correct, prompt, exp = rng.choice(connectors_b1)
        options = [correct] + [c for c, _, _ in connectors_b1 if c != correct]
        rng.shuffle(options)
        questions.append({
            "id": qid,
            "level": "B1",
            "topic": "Connecteurs et logique",
            "question": prompt,
            "options": options,
            "answer_index": options.index(correct),
            "explanation": exp,
        })

    return questions


def shuffle_question_options(question: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    copied = dict(question)
    indexed = list(enumerate(question["options"]))
    rng.shuffle(indexed)
    copied["options"] = [text for _, text in indexed]
    copied["answer_index"] = [orig_i for orig_i, _ in indexed].index(question["answer_index"])
    return copied


def build_session_quiz(
    bank: list[dict[str, Any]],
    seen_ids: set[int] | list[int],
    weak_topics: set[str] | list[str] | None = None,
    n_a2: int = 30,
    n_b1: int = 10,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    seen = set(seen_ids)
    weak = set(weak_topics or [])

    def _pick(level: str, target_count: int) -> list[dict[str, Any]]:
        pool = [q for q in bank if q.get("level") == level]
        unseen = [q for q in pool if q["id"] not in seen]
        if len(unseen) < target_count:
            seen_in_level = [q for q in pool if q["id"] in seen]
            rng.shuffle(seen_in_level)
            unseen.extend(seen_in_level[: max(0, target_count - len(unseen))])

        unseen.sort(key=lambda q: (0 if q.get("topic") in weak else 1, rng.random()))
        selected = unseen[:target_count]

        if len(selected) < target_count:
            missing = target_count - len(selected)
            extra = generate_parametric_questions(
                count_a2=missing if level == "A2" else 0,
                count_b1=missing if level == "B1" else 0,
                seed=rng.randint(1, 10_000_000),
            )
            selected.extend(extra)

        return [shuffle_question_options(q, rng) for q in selected]

    quiz = _pick("A2", n_a2) + _pick("B1", n_b1)
    rng.shuffle(quiz)
    return quiz
