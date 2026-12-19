import unittest

import generate_db
from assets.question_engine import generate_parametric_questions


class QuestionGenerationTests(unittest.TestCase):
    def setUp(self):
        generate_db.seen_questions.clear()
        generate_db.batch_data.clear()

    def tearDown(self):
        generate_db.seen_questions.clear()
        generate_db.batch_data.clear()

    def test_duration_markers_match_the_verb_aspect(self):
        questions = generate_parametric_questions(count_a2=90, count_b1=0, seed=4)
        expected_markers = {
            "a acheté": "il y a",
            "a travaillé": "pendant",
            "habitons": "depuis",
        }

        for question in questions:
            answer = question["options"][question["answer_index"]]
            completed = question["question"].replace("___", answer)
            for verb, marker in expected_markers.items():
                if verb in completed:
                    self.assertEqual(answer, marker)

    def test_subjunctive_questions_use_elision_and_subject_specific_forms(self):
        generate_db.generate_entry_b1_b2()
        questions = [
            row for row in generate_db.batch_data if row[2] == "ENTRY_B1_SUBJ"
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
            "Pronoms & Locutions": "faute de quoi les services risquent",
        }
        completed_by_topic = {}

        for row in generate_db.batch_data:
            if row[2] not in {"B1_QC_CONN", "B2_PRO_MEDIA"}:
                continue
            completed = row[3].replace("___", row[8]).lower()
            completed_by_topic[row[1]] = completed

        for topic, fragment in expectations.items():
            self.assertIn(fragment, completed_by_topic[topic])


if __name__ == "__main__":
    unittest.main()
