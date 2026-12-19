from __future__ import annotations

import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

MAX_QUESTIONS_PER_GRAMMAR_FAMILY = 8
_DURATION_NUMBER_WORDS = (
    "un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|"
    "treize|quatorze|quinze|seize|vingt|trente|quarante|cinquante|cent"
)
_DURATION_UNITS = "ans?|mois|jours?|heures?|minutes?|semaines?|annees?"


def template_key(question: str | dict[str, Any]) -> str:
    """Return a stem signature that ignores punctuation and numeric variants."""
    stem = question.get("question", "") if isinstance(question, dict) else question
    stem = unicodedata.normalize("NFKC", str(stem)).casefold()
    stem = re.sub(r"\d+(?:[.,]\d+)?", " number ", stem)
    stem = re.sub(
        rf"\b(?:{_DURATION_NUMBER_WORDS})\s+(?=(?:{_DURATION_UNITS})\b)",
        "number ",
        stem,
    )
    stem = re.sub(r"_{2,}|\.{3,}", " blank ", stem)
    stem = "".join(
        " " if unicodedata.category(char).startswith(("P", "S")) else char
        for char in stem
    )
    return " ".join(stem.split())


def _grammar_family(question: dict[str, Any]) -> str:
    family = question.get("grammar_family") or question.get("topic") or question.get("level") or "general"
    family = unicodedata.normalize("NFKC", str(family)).casefold()
    return " ".join(family.split())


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
    a2_templates = [
        ("Nous avons visité ce musée ___ trois ans.", "il y a", ["il y a", "depuis", "pendant"], "« Il y a trois ans » situe cette visite achevée à un moment précis du passé; le passé composé s’emploie donc avec « il y a », et non « depuis ».", "Temps et durée"),
        ("Claire a travaillé à Montréal ___ deux ans, puis elle a déménagé.", "pendant", ["depuis", "il y a", "pendant"], "« Pendant deux ans » indique la durée achevée de cette action.", "Temps et durée"),
        ("Nous habitons à Québec ___ cinq ans.", "depuis", ["depuis", "il y a", "pendant"], "« Depuis cinq ans » indique une situation commencée dans le passé et toujours en cours; le présent « habitons » est donc utilisé.", "Temps et durée"),
        ("Le vieux pont a été inauguré ___ dix ans.", "il y a", ["il y a", "depuis", "pendant"], "« Il y a dix ans » indique le moment passé de l’inauguration.", "Temps et durée"),
        ("L’autobus est resté au terminus ___ quinze minutes.", "pendant", ["depuis", "il y a", "pendant"], "« Pendant quinze minutes » exprime une durée achevée.", "Temps et durée"),
        ("Marc travaille à la clinique ___ septembre.", "depuis", ["depuis", "il y a", "pendant"], "« Depuis septembre » indique une situation qui continue.", "Temps et durée"),
        ("Hier, Amélie ___ au marché avant le dîner.", "est allée", ["est allée", "a allé", "allait"], "« Aller » se conjugue avec « être » au passé composé.", "Passé composé"),
        ("Nous ___ nos billets en ligne ce matin.", "avons acheté", ["avons acheté", "sommes acheté", "achetions"], "Le passé composé de « acheter » se forme avec « avoir ».", "Passé composé"),
        ("Les enfants ___ dans la cour après l’école.", "ont joué", ["ont joué", "sont joués", "jouaient"], "Le passé composé de « jouer » se forme avec « avoir ».", "Passé composé"),
        ("Tu ___ tôt pour prendre le premier autobus.", "es parti", ["es parti", "as parti", "partais"], "« Partir » se conjugue avec « être » au passé composé.", "Passé composé"),
        ("Elles ___ le rapport hier soir.", "ont terminé", ["ont terminé", "sont terminées", "terminaient"], "Le passé composé de « terminer » se forme avec « avoir ».", "Passé composé"),
        ("On ___ le train à 8 h ce matin.", "a pris", ["a pris", "est pris", "prenait"], "Le passé composé de « prendre » se forme avec « avoir ».", "Passé composé"),
        ("La bibliothèque se trouve ___ l’hôtel de ville, juste à côté.", "près de", ["près de", "pendant", "depuis"], "« Près de » indique la proximité d’un lieu.", "Prépositions de lieu"),
        ("Le café est ___ la banque, de l’autre côté de la rue.", "en face de", ["en face de", "à cause de", "avant"], "« En face de » indique une position opposée.", "Prépositions de lieu"),
        ("La pharmacie est ___ la boulangerie et le dépanneur.", "entre", ["entre", "pendant", "depuis"], "« Entre » situe un lieu au milieu de deux autres.", "Prépositions de lieu"),
        ("Le stationnement souterrain se trouve ___ l’immeuble.", "sous", ["sous", "vers", "durant"], "« Sous » indique une position inférieure.", "Prépositions de lieu"),
        ("La poste est ___ du parc, au bout de la rue.", "loin", ["loin", "pendant", "depuis"], "« Loin de » indique une grande distance.", "Prépositions de lieu"),
        ("Le dépanneur est ___, à l’intersection de la rue Saint-Denis et de la rue Sherbrooke.", "au coin", ["au coin", "à cause", "depuis"], "« Au coin de » situe un endroit à l’intersection de rues.", "Prépositions de lieu"),
        ("Demain, la clinique ___ ses portes à 9 h.", "ouvrira", ["ouvrira", "ouvrait", "ouvrirait"], "Le futur simple situe l’ouverture dans l’avenir.", "Futur et conditionnel"),
        ("Si j’avais le choix, j’___ près du métro.", "habiterais", ["habiterais", "habiterai", "habitais"], "Le conditionnel présent exprime ici une situation hypothétique.", "Futur et conditionnel"),
        ("Dès que nous ___ le dossier, nous vous appellerons.", "aurons reçu", ["aurons reçu", "recevions", "recevrions"], "Après « dès que », le futur antérieur marque l’action achevée avant l’appel.", "Futur et conditionnel"),
        ("Demain, vous ___ présenter une pièce d’identité.", "devrez", ["devrez", "devez", "devriez"], "Le futur simple exprime une obligation à venir.", "Futur et conditionnel"),
        ("Si le bus n’arrive pas, nous ___ un taxi.", "prendrons", ["prendrons", "prenions", "prendrions"], "Le futur simple présente la conséquence probable.", "Futur et conditionnel"),
        ("À ta place, j’___ le propriétaire avant de signer.", "appellerais", ["appellerais", "appellerai", "appelais"], "Le conditionnel exprime un conseil hypothétique.", "Futur et conditionnel"),
        ("Tu as vu les clés ? Oui, je ___ ai mises sur la table.", "les", ["les", "lui", "y"], "Le pronom « les » remplace ici « les clés ».", "Pronoms compléments"),
        ("Marie pense à son examen ? Elle ___ pense souvent.", "y", ["y", "en", "lui"], "« Y » remplace le complément introduit par « à ».", "Pronoms compléments"),
        ("Vous avez parlé au directeur ? Oui, nous ___ avons parlé.", "lui", ["lui", "le", "en"], "« Lui » remplace le complément indirect « au directeur ».", "Pronoms compléments"),
        ("Il achète du pain chaque matin ? Oui, il ___ achète.", "en", ["en", "y", "lui"], "« En » remplace ici le complément introduit par « du ».", "Pronoms compléments"),
        ("Les documents ? Je ___ envoie demain matin.", "les", ["les", "leur", "y"], "« Les » remplace le complément direct « les documents ».", "Pronoms compléments"),
        ("Tu réponds à tes parents ce soir ? Oui, je ___ réponds.", "leur", ["leur", "les", "en"], "« Leur » remplace le complément indirect « à tes parents ».", "Pronoms compléments"),
    ]
    b1_templates = [
        ("Les coûts ont diminué ; ___, le chantier avance plus rapidement.", "par conséquent", ["par conséquent", "malgré", "quoique"], "« Par conséquent » introduit la conséquence logique.", "Connecteurs et logique"),
        ("___ les inscriptions soient terminées, le centre ajoutera un groupe.", "pourvu que", ["pourvu que", "puisque", "malgré"], "« Pourvu que » exprime une condition et exige le subjonctif.", "Connecteurs et logique"),
        ("La direction souhaite que les employés ___ à la consultation.", "participent", ["participent", "participeront", "participaient"], "Après « souhaiter que », le subjonctif est attendu.", "Subjonctif présent"),
        ("Il est essentiel que chaque demandeur ___ son adresse.", "fournisse", ["fournisse", "fournira", "fournissait"], "« Il est essentiel que » déclenche le subjonctif.", "Subjonctif présent"),
        ("La directrice a annoncé que les résultats ___ publiés le lendemain.", "seraient", ["seraient", "seront", "sont"], "Au discours indirect après un verbe au passé, le futur devient conditionnel.", "Discours indirect"),
        ("Le conseiller a expliqué qu’il ___ le dossier le jour même.", "transmettrait", ["transmettrait", "transmettra", "transmet"], "Le futur dans le passé se transpose au conditionnel.", "Discours indirect"),
        ("Voici le règlement ___ les locataires doivent se conformer.", "auquel", ["auquel", "que", "dont"], "« Se conformer » se construit avec « à » : « auquel » reprend le règlement.", "Pronoms relatifs"),
        ("C’est une mesure ___ les effets se feront sentir rapidement.", "dont", ["dont", "que", "où"], "« Dont » remplace le complément introduit par « de ».", "Pronoms relatifs"),
        ("Le service vous répondra ___ réception de votre demande.", "dès", ["dès", "depuis", "pendant"], "« Dès réception » signifie « aussitôt après la réception ».", "Registre administratif"),
        ("Veuillez joindre une preuve d’adresse, ___ votre dossier ne pourra être traité.", "faute de quoi", ["faute de quoi", "bien que", "à condition que"], "« Faute de quoi » annonce la conséquence d’une omission.", "Registre administratif"),
    ]

    def create_questions(templates: list[tuple], level: str, count: int, start_id: int) -> list[dict[str, Any]]:
        candidates = list(templates)
        rng.shuffle(candidates)
        questions = []
        seen_keys: set[str] = set()
        for question_id, (prompt, correct, options, explanation, family) in enumerate(candidates, start_id + 1):
            key = template_key(prompt)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            shuffled_options = list(options)
            rng.shuffle(shuffled_options)
            questions.append({
                "id": question_id,
                "level": level,
                "topic": family,
                "grammar_family": family,
                "question": prompt,
                "options": shuffled_options,
                "answer_index": shuffled_options.index(correct),
                "explanation": explanation,
                "template_key": key,
            })
            if len(questions) == count:
                break
        return questions

    return create_questions(a2_templates, "A2", count_a2, 10000) + create_questions(
        b1_templates, "B1", count_b1, 20000
    )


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
    selected: list[dict[str, Any]] = []
    selected_keys: set[str] = set()
    family_counts: Counter[str] = Counter()

    def _add_candidates(candidates: list[dict[str, Any]], level: str, target_count: int) -> None:
        level_count = sum(q.get("level") == level for q in selected)
        candidates.sort(key=lambda q: (0 if q.get("topic") in weak else 1, rng.random()))
        for question in candidates:
            if level_count >= target_count:
                break
            key = template_key(question)
            family = _grammar_family(question)
            if (
                key in selected_keys
                or family_counts[family] >= MAX_QUESTIONS_PER_GRAMMAR_FAMILY
            ):
                continue
            selected.append(question)
            selected_keys.add(key)
            family_counts[family] += 1
            level_count += 1

    for level, target_count in (("A2", n_a2), ("B1", n_b1)):
        bank_pool = [q for q in bank if q.get("level") == level]
        unseen = [q for q in bank_pool if q.get("id") not in seen]
        previously_seen = [q for q in bank_pool if q.get("id") in seen]
        _add_candidates(unseen, level, target_count)
        _add_candidates(previously_seen, level, target_count)
        level_count = sum(q.get("level") == level for q in selected)
        if level_count < target_count:
            generated = generate_parametric_questions(
                count_a2=30 if level == "A2" else 0,
                count_b1=10 if level == "B1" else 0,
                seed=rng.randint(1, 10_000_000),
            )
            _add_candidates(
                [q for q in generated if q.get("level") == level],
                level,
                target_count,
            )

    quiz = [shuffle_question_options(q, rng) for q in selected]
    rng.shuffle(quiz)
    return quiz
