import json
import sqlite3
import unittest
from collections import Counter
from pathlib import Path

import generate_db
from assets.question_engine import (
    MAX_QUESTIONS_PER_GRAMMAR_FAMILY,
    build_session_quiz,
    generate_parametric_questions,
    template_key,
)


class QuestionGenerationTests(unittest.TestCase):
    def setUp(self):
        generate_db.seen_questions.clear()
        generate_db.seen_template_keys.clear()
        generate_db.batch_data.clear()

    def tearDown(self):
        generate_db.seen_questions.clear()
        generate_db.seen_template_keys.clear()
        generate_db.batch_data.clear()

    def test_duration_markers_match_the_verb_aspect(self):
        questions = generate_parametric_questions(count_a2=90, count_b1=0, seed=4)
        expected_markers = {
            "avons visité": "il y a",
            "a travaillé": "pendant",
            "habitons": "depuis",
        }

        for question in questions:
            answer = question["options"][question["answer_index"]]
            completed = question["question"].replace("___", answer)
            for verb, marker in expected_markers.items():
                if verb in completed:
                    self.assertEqual(answer, marker)
                    if marker == "il y a":
                        self.assertIn("musée", completed)
                        self.assertIn("passé composé", question["explanation"])
                    if marker == "depuis":
                        self.assertIn("présent", question["explanation"])

    def test_data_json_duration_item_uses_present_with_depuis(self):
        data = json.loads((Path(__file__).parents[1] / "data.json").read_text(encoding="utf-8"))
        item = data["placement_test"][11]
        self.assertIn("habite", item["question"])
        self.assertEqual(item["answer"], "depuis")
        self.assertIn("toujours en cours", item["explanation"])

    def test_generated_verb_questions_elide_je_and_j_before_vowels(self):
        generate_db.generate_entry_a2_b1()
        questions = [row[3] for row in generate_db.batch_data]

        self.assertIn("Choisissez le bon verbe : J'___ un livre intéressant.", questions)
        self.assertIn("Mettez au passé composé (manger) : Hier soir, j'___ rapidement.", questions)
        self.assertFalse(any("Je ___ un livre intéressant" in question for question in questions))
        self.assertFalse(any("j' ___" in question for question in questions))
        for row in generate_db.batch_data:
            self.assertIn(row[8], row[4:8])
            self.assertTrue(row[9])

    def test_subjunctive_questions_use_elision_and_subject_specific_forms(self):
        generate_db.generate_entry_b1_b2()
        questions = [
            row for row in generate_db.batch_data if row[2].startswith("ENTRY_B1_SUBJ_")
        ]

        self.assertTrue(any("qu'il ___" in row[3] for row in questions))
        for row in questions:
            question = row[3]
            answer = row[8]
            self.assertNotIn("que il", question)
            self.assertNotIn("qu' il", question)
            self.assertIn(" ___ ", question)
            self.assertTrue(answer.isalpha())

    def test_b1_b2_connectors_match_their_clauses(self):
        generate_db.generate_b1(limit=3000)
        generate_db.generate_b2(limit=3000)
        expectations = {
            "Subjonctif / Concession": "bien que la météo soit",
            "Cause évidente": "puisque le bureau est fermé",
            "But": "afin que les résidents puissent",
            "Opposition": "tandis que sa collègue marche",
            "Condition": "à condition que le demandeur présente",
            "Subjonctif & Nuances B2": "pourvu que les objectifs soient atteints",
            "Concession soutenue": "quoique les investissements publics soient maintenus",
            "Articulateurs logiques": "en revanche, les coûts ont continué",
            "Addition formelle": "de surcroît, des mesures supplémentaires ont été proposées",
            "Pronoms & Locutions": "faute de quoi les services auraient été interrompus",
        }
        completed_by_topic = {}

        for row in generate_db.batch_data:
            if not row[2].startswith(("B1_QC_CONN_", "B2_PRO_MEDIA_")):
                continue
            completed = row[3].replace("___", row[8]).lower()
            completed_by_topic[row[1]] = completed

        for topic, fragment in expectations.items():
            self.assertIn(fragment, completed_by_topic[topic])

    def test_subjunctive_templates_use_compatible_verb_complements(self):
        generate_db.generate_entry_b1_b2()
        completed = [
            row[3].replace("___", row[8]).lower()
            for row in generate_db.batch_data
            if row[2].startswith("ENTRY_B1_SUBJ_")
        ]
        self.assertTrue(any("tu fasses un effort supplémentaire" in q for q in completed))
        self.assertTrue(any("il aille à la bibliothèque" in q for q in completed))
        self.assertTrue(any("nous sachions où se trouve le dossier" in q for q in completed))
        self.assertTrue(any("vous puissiez assister à la réunion" in q for q in completed))
        self.assertTrue(any("elle prenne des mesures concrètes" in q for q in completed))
        self.assertFalse(any("sachions un effort supplémentaire" in q for q in completed))
        self.assertFalse(any("aille la vérité" in q for q in completed))

    def test_question_sources_have_unique_normalized_stems(self):
        root = Path(__file__).parents[1]
        data = json.loads((root / "data.json").read_text(encoding="utf-8"))
        stems = []

        def collect_questions(value):
            if isinstance(value, dict):
                if isinstance(value.get("question"), str):
                    stems.append(value["question"])
                for child in value.values():
                    collect_questions(child)
            elif isinstance(value, list):
                for child in value:
                    collect_questions(child)

        collect_questions(data)
        normalized_json_stems = [template_key(stem) for stem in stems]
        self.assertEqual(len(normalized_json_stems), len(set(normalized_json_stems)))

        with sqlite3.connect(root / "tefaq_quebec.db") as conn:
            db_stems = [
                row[0]
                for row in conn.execute("SELECT question_text FROM questions")
            ]
        normalized_db_stems = [template_key(stem) for stem in db_stems]
        self.assertEqual(len(normalized_db_stems), len(set(normalized_db_stems)))

    def test_template_key_normalizes_duration_number_variants(self):
        first = template_key("Nous habitons à Québec ___ deux ans.")
        second = template_key("Nous habitons à Québec ___ cinq ans.")
        third = template_key("Nous habitons à Québec ___ 5 ans.")

        self.assertEqual(first, second)
        self.assertEqual(second, third)

    def test_generated_database_has_one_row_per_logical_template(self):
        generate_db.generate_entry_a2_b1()
        generate_db.generate_entry_b1_b2()
        generate_db.generate_b1()
        generate_db.generate_b2()
        logical_templates = [
            (row[0], row[1], row[2])
            for row in generate_db.batch_data
        ]
        self.assertEqual(len(logical_templates), len(set(logical_templates)))

    def test_session_draw_has_40_distinct_stems_and_capped_families(self):
        root = Path(__file__).parents[1]
        bank = json.loads(
            (root / "assets" / "questions_bank.json").read_text(encoding="utf-8")
        )
        quiz = build_session_quiz(bank, seen_ids=set(), seed=12)

        self.assertEqual(len(quiz), 40)
        self.assertEqual(Counter(q["level"] for q in quiz), {"A2": 30, "B1": 10})
        keys = [template_key(question) for question in quiz]
        self.assertEqual(len(keys), len(set(keys)))
        family_counts = Counter(
            question.get("grammar_family", question["topic"]) for question in quiz
        )
        self.assertLessEqual(max(family_counts.values()), MAX_QUESTIONS_PER_GRAMMAR_FAMILY)


if __name__ == "__main__":
    unittest.main()
