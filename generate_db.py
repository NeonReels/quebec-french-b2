import json
import random
import sqlite3

DB_NAME = "tefaq_quebec.db"

seen_questions = set()
seen_template_keys = set()
batch_data = []


def init_db():
    conn = sqlite3.connect(DB_NAME, timeout=30.0)
    conn.execute("PRAGMA journal_mode=DELETE;")
    conn.execute("PRAGMA synchronous=FULL;")
    c = conn.cursor()

    c.execute("DROP TABLE IF EXISTS questions")
    c.execute("""
        CREATE TABLE questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT NOT NULL,
            category TEXT NOT NULL,
            template_id TEXT NOT NULL,
            question_text TEXT NOT NULL UNIQUE,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_option TEXT NOT NULL,
            explanation TEXT NOT NULL,
            hint TEXT NOT NULL,
            audio_text TEXT
        )
    """)
    conn.commit()
    return conn


def add_q(level, category, tpl_id, q_text, opts, ans, exp, hint, audio=None):
    template_key = (level, category, tpl_id)
    if (
        q_text in seen_questions
        or template_key in seen_template_keys
        or len(opts) != 4
    ):
        return False
    seen_questions.add(q_text)
    seen_template_keys.add(template_key)
    shuffled = list(opts)
    random.shuffle(shuffled)
    opt_a, opt_b, opt_c, opt_d = shuffled
    batch_data.append((
        level,
        category,
        tpl_id,
        q_text,
        opt_a,
        opt_b,
        opt_c,
        opt_d,
        ans,
        exp,
        hint,
        audio or q_text,
    ))
    return True


def generate_entry_a2_b1(target_count=150):
    subjects = [
        ("Je", "suis", "ai", "vais", "fais"),
        ("Tu", "es", "as", "vas", "fais"),
        ("Il", "est", "a", "va", "fait"),
        ("Elle", "est", "a", "va", "fait"),
        ("Nous", "sommes", "avons", "allons", "faisons"),
        ("Vous", "êtes", "avez", "allez", "faites"),
        ("Ils", "sont", "ont", "vont", "font"),
        ("Elles", "sont", "ont", "vont", "font"),
    ]
    places = [
        ("à la séance de consultation", "pour présenter les observations recueillies"),
        ("à la réunion du comité", "pour examiner les soumissions reçues"),
        ("à la rencontre des résidents", "pour discuter du dossier"),
        ("à la consultation publique", "pour faire valoir les réserves du comité"),
        ("au bureau du comité", "pour étudier le dossier"),
        ("à la séance d’information des résidents", "pour expliquer les répercussions possibles"),
        ("à la rencontre du comité", "pour comparer les soumissions"),
        ("à l’audience de consultation", "pour présenter les conclusions du dossier"),
        ("à la table de consultation des résidents", "pour discuter des options"),
        ("à la réunion du comité", "pour présenter l’analyse des soumissions"),
    ]
    objects = [
        ("accès au dossier complet avant la séance de consultation", "avoir"),
        ("valoir mes réserves lors de la consultation publique", "faire"),
        ("conscient des répercussions possibles de cette mesure", "être"),
        ("une copie du dossier de consultation", "avoir"),
        ("la synthèse des soumissions au comité", "faire"),
        ("en retard à la séance de consultation", "être"),
        ("deux exemplaires du dossier", "avoir"),
        ("le suivi des soumissions du comité", "faire"),
        ("satisfait(e) des résultats de la consultation", "être"),
        ("beaucoup de travail pour le comité", "avoir"),
        ("les vérifications du dossier", "faire"),
        ("prêt(e) à présenter les observations au comité", "être"),
    ]
    verbs_pc = [
        ("manger", "ai mangé", "a mangé", "avons mangé", "ont mangé"),
        ("finir", "ai fini", "a fini", "avons fini", "ont fini"),
        ("vendre", "ai vendu", "a vendu", "avons vendu", "ont vendu"),
        ("choisir", "ai choisi", "a choisi", "avons choisi", "ont choisi"),
    ]
    subjs_pc = [("J'", 1), ("Il", 2), ("Elle", 2), ("Nous", 3), ("Ils", 4), ("Elles", 4)]

    count = 0
    present_target = target_count - min(target_count, len(verbs_pc) * len(subjs_pc))
    for subject_index, (subj, v_etre, v_avoir, v_aller, v_faire) in enumerate(subjects, 1):
        if count >= present_target:
            break
        for place_index, (place, reason) in enumerate(places, 1):
            if count >= present_target:
                break
            q = f"Complétez en respectant le registre formel : {subj} ___ {place} {reason}."
            explanation = (
                f"Au présent, « aller » se conjugue « {v_aller} » avec « {subj} »; "
                "le verbe exprime ici le déplacement vers une séance de consultation."
            )
            if add_q(
                "A2_B1_ENTRY",
                "Verbe Aller",
                f"ENTRY_A2_ALLER_{subject_index:02d}_{place_index:02d}",
                q,
                [v_aller, v_etre, v_avoir, v_faire],
                v_aller,
                explanation,
                "Choisissez la conjugaison du verbe « aller ».",
            ):
                count += 1

        if count >= present_target:
            break
        for object_index, (obj, v_type) in enumerate(objects, 1):
            if count >= present_target:
                break
            ans = v_avoir if v_type == "avoir" else (v_faire if v_type == "faire" else v_etre)
            subject_text = "J'" if subj == "Je" and v_type == "avoir" else subj
            blank = "___" if subject_text == "J'" else " ___"
            q = f"Choisissez la forme verbale adaptée au contexte : {subject_text}{blank} {obj}."
            if v_type == "avoir":
                explanation = (
                    f"Dans la locution « avoir accès à », le verbe s’accorde au "
                    f"présent avec « {subj} » sous la forme « {ans} »."
                )
            elif v_type == "faire":
                explanation = (
                    f"« Faire valoir » signifie présenter ou défendre un argument; "
                    f"avec « {subj} », le présent de « faire » est « {ans} »."
                )
            else:
                explanation = (
                    f"« Conscient de » est un attribut décrivant le sujet; au présent, "
                    f"« être » se conjugue « {ans} » avec « {subj} »."
                )
            if add_q(
                "A2_B1_ENTRY",
                f"Verbe {v_type.capitalize()}",
                f"ENTRY_A2_{v_type.upper()}_{subject_index:02d}_{object_index:02d}",
                q,
                [v_etre, v_avoir, v_aller, v_faire],
                ans,
                explanation,
                f"Pensez à l'auxiliaire/verbe « {v_type} ».",
            ):
                count += 1

    contexts_pc = {
        "manger": (
            "Lors de la séance de consultation",
            "un repas léger avant le début des échanges.",
        ),
        "finir": (
            "Avant l’échéance fixée par le comité",
            "l’analyse comparative des soumissions.",
        ),
        "vendre": (
            "À la suite de la réorganisation",
            "mon véhicule afin de financer le déménagement.",
        ),
        "choisir": (
            "Pour répondre aux besoins des résidents",
            "une solution moins coûteuse.",
        ),
    }
    for verb_index, (inf, c1, c2, c3, c4) in enumerate(verbs_pc, 1):
        for subject_index, (s, idx) in enumerate(subjs_pc, 1):
            if count >= target_count:
                return count
            forms = [c1, c2, c3, c4]
            ans = forms[idx - 1]
            subj_str = "j'" if s == "J'" else s.lower()
            blank = "___" if s == "J'" else " ___"
            context, completion = contexts_pc[inf]
            q = (
                f"Mettez au passé composé ({inf}) : {context}, "
                f"{subj_str}{blank} {completion}"
            )
            explanation = (
                f"Le passé composé de « {inf} » se forme ici avec l’auxiliaire "
                f"« avoir »; à la première personne du singulier, la forme complète "
                f"est « {ans} » (auxiliaire « ai » + participe passé "
                f"« {ans.removeprefix('ai ')} »)."
            )
            if add_q(
                "A2_B1_ENTRY",
                "Passé Composé",
                f"ENTRY_A2_PC_{verb_index:02d}_{subject_index:02d}",
                q,
                forms,
                ans,
                explanation,
                "Repérez l’auxiliaire et le participe passé qui conviennent au sujet.",
            ):
                count += 1
    return count


def generate_entry_b1_b2(target_count=50):
    triggers = [
        "Il faut que",
        "Je souhaite que",
        "Il est essentiel que",
        "Bien que",
        "Pour que",
        "Il est rare que",
        "Je doute que",
        "Avant que",
        "Il vaut mieux que",
        "Je préfère que",
    ]
    verbs = [
        ("faire", "tu fasses", "tu fais", "tu feras", "tu faisais"),
        ("aller", "il aille", "il va", "il ira", "il allait"),
        ("savoir", "nous sachions", "nous savons", "nous saurons", "nous savions"),
        ("pouvoir", "vous puissiez", "vous pouvez", "vous pourrez", "vous pouviez"),
        ("prendre", "elle prenne", "elle prend", "elle prendra", "elle prenait"),
    ]
    ends_by_verb = {
        "faire": [
            "un effort supplémentaire.",
            "ce travail à temps.",
            "la cuisine.",
            "attention à la sécurité.",
        ],
        "aller": [
            "à la bibliothèque.",
            "à la réunion.",
            "au bureau demain.",
            "chez le médecin.",
        ],
        "savoir": [
            "où se trouve le dossier.",
            "comment résoudre ce problème.",
            "la vérité.",
            "répondre à la question.",
        ],
        "pouvoir": [
            "assister à la réunion.",
            "faire ce travail à temps.",
            "aller au bureau demain.",
            "dire la vérité.",
            "réussir l'examen.",
        ],
        "prendre": [
            "des mesures concrètes.",
            "une décision rapide.",
            "le train de 8 h.",
            "une pause.",
            "la parole.",
        ],
    }

    count = 0
    for trigger_index, trig in enumerate(triggers, 1):
        for verb_index, (inf, subj_f, ind_f, fut_f, imp_f) in enumerate(verbs, 1):
            for ending_index, end in enumerate(ends_by_verb[inf], 1):
                if count >= target_count:
                    return count
                subject = subj_f.split(" ", 1)[0]
                question_trigger = trig[:-3] + "qu'" if subject in {"il", "elle"} and trig.endswith("que") else trig
                subject_prefix = subject if question_trigger.endswith("'") else f" {subject}"
                forms = [form.split(" ", 1)[1] for form in (subj_f, ind_f, fut_f, imp_f)]
                q = f"Conjuguez correctement ({inf}) : {question_trigger}{subject_prefix} ___ {end}"
                if add_q(
                    "B1_B2_ENTRY",
                    "Subjonctif Présent",
                    f"ENTRY_B1_SUBJ_{trigger_index:02d}_{verb_index:02d}_{ending_index:02d}",
                    q,
                    forms,
                    forms[0],
                    f"L'expression '{trig}' exige le subjonctif ({subj_f}).",
                    "Cette locution déclenche le subjonctif présent.",
                ):
                    count += 1
    return count


B1_QUESTION_TEMPLATES = [
    ("Subjonctif / Concession", "Ce matin, ___ la météo soit incertaine, l'étudiant à Montréal maintient la sortie.", ["bien que", "parce que", "malgré", "pendant"], "bien que", "« Bien que » exprime une concession et demande le subjonctif « soit ».", "Repérez la concession et le subjonctif."),
    ("Subjonctif / Concession", "___ les tarifs aient augmenté, la bibliothèque demeure très fréquentée.", ["bien que", "puisque", "malgré", "pendant"], "bien que", "« Bien que » est suivi du subjonctif « aient augmenté ».", "La concession se construit avec le subjonctif."),
    ("Subjonctif / Concession", "___ la route soit enneigée, le service de déneigement circule normalement.", ["quoique", "puisque", "malgré", "pendant"], "quoique", "« Quoique » introduit une concession et se construit avec le subjonctif « soit ».", "Choisissez une conjonction de concession suivie du subjonctif."),
    ("Subjonctif / Concession", "___ elle soit nouvelle dans l’équipe, Nadia connaît déjà bien le dossier.", ["bien que", "comme", "malgré", "puisque"], "bien que", "« Bien que » est suivi du subjonctif « soit ».", "La concession demande le subjonctif."),
    ("Subjonctif / Concession", "___ les délais soient courts, le groupe terminera le projet à temps.", ["bien que", "parce que", "malgré", "dès que"], "bien que", "« Bien que » présente une concession et est suivi du subjonctif « soient ».", "Repérez le contraste entre les délais courts et la réussite du projet."),
    ("Cause évidente", "___ le bureau est fermé, l'étudiant à Montréal reporte sa visite.", ["puisque", "bien que", "malgré", "pendant"], "puisque", "« Puisque » présente une cause connue; la proposition se construit à l’indicatif (« est fermé »).", "Une cause connue est suivie de l’indicatif."),
    ("Cause évidente", "___ le métro est interrompu, plusieurs usagers prennent l’autobus.", ["comme", "quoique", "malgré", "pendant"], "comme", "« Comme » introduit ici la cause à l’indicatif (« est interrompu »).", "La cause est donnée au début de la phrase."),
    ("Cause évidente", "___ vous avez déjà transmis le formulaire, aucune autre copie n’est nécessaire.", ["puisque", "afin que", "malgré", "tandis que"], "puisque", "« Puisque » introduit une cause présentée comme déjà connue.", "Choisissez le connecteur qui justifie la seconde proposition."),
    ("Cause évidente", "Le match a été reporté ___ le terrain était impraticable.", ["parce que", "bien que", "à condition que", "malgré"], "parce que", "« Parce que » introduit la cause à l’indicatif (« était »).", "La seconde proposition explique le report."),
    ("Cause évidente", "___ la demande est urgente, nous traiterons le dossier aujourd’hui.", ["comme", "pour que", "malgré", "tandis que"], "comme", "« Comme » exprime la cause et se place naturellement en tête de phrase.", "La demande urgente justifie le traitement aujourd’hui."),
    ("But", "Le centre prolonge ses heures d’ouverture ___ les résidents puissent renouveler leur carte.", ["afin que", "parce que", "malgré", "pendant"], "afin que", "« Afin que » exprime le but et est suivi du subjonctif « puissent ».", "Le renouvellement de la carte est le but de l’ouverture prolongée."),
    ("But", "La ville ajoute un autobus express pour que les travailleurs ___ au centre-ville à l’heure.", ["arrivent", "arriveront", "arrivaient", "sont arrivés"], "arrivent", "Après « pour que », le subjonctif « arrivent » est requis.", "Une proposition de but demande le subjonctif."),
    ("But", "Le conseiller a résumé les étapes afin que chacun ___ la procédure.", ["comprenne", "comprendra", "comprenait", "a compris"], "comprenne", "« Afin que » est suivi du subjonctif « comprenne ».", "Le résumé vise à aider chacun à comprendre."),
    ("But", "Nous avons déplacé la rencontre pour que les parents ___ y participer.", ["puissent", "pourront", "pouvaient", "ont pu"], "puissent", "Après « pour que », le subjonctif « puissent » est requis.", "Le déplacement a pour but de permettre la participation."),
    ("But", "L’école a envoyé un rappel afin que les élèves ___ leur formulaire avant lundi.", ["remettent", "remettront", "remettaient", "ont remis"], "remettent", "« Afin que » appelle le subjonctif « remettent ».", "Le rappel vise à obtenir les formulaires."),
    ("Opposition", "Cette semaine, l'étudiant à Montréal prend l’autobus, ___ sa collègue marche jusqu’au travail.", ["tandis que", "à cause de", "malgré", "pendant"], "tandis que", "« Tandis que » relie deux propositions à l’indicatif et marque leur opposition.", "Comparez les deux moyens de transport."),
    ("Opposition", "___ le centre-ville est animé, ce quartier demeure paisible.", ["alors que", "par conséquent", "afin que", "malgré"], "alors que", "« Alors que » oppose deux situations présentées à l’indicatif.", "Les deux lieux sont décrits en contraste."),
    ("Opposition", "Le tarif étudiant est réduit, ___ le tarif régulier demeure inchangé.", ["tandis que", "donc", "parce que", "afin que"], "tandis que", "« Tandis que » met en contraste les deux tarifs.", "Les deux propositions présentent des situations opposées."),
    ("Opposition", "Certains préfèrent le train, ___ d’autres choisissent l’autobus.", ["alors que", "puisque", "pour que", "malgré"], "alors que", "« Alors que » oppose ici deux préférences.", "Le connecteur introduit un contraste entre les groupes."),
    ("Opposition", "___ le premier groupe part à 8 h, le second partira à 9 h.", ["tandis que", "par conséquent", "afin que", "à cause de"], "tandis que", "« Tandis que » oppose les heures de départ des deux groupes.", "Comparez les heures indiquées."),
    ("Opposition", "Le premier bureau reçoit les clients sans rendez-vous, ___ le second fonctionne uniquement sur réservation.", ["alors que", "puisque", "pour que", "malgré"], "alors que", "« Alors que » introduit une opposition entre les deux modes de fonctionnement.", "Les bureaux appliquent des règles différentes."),
    ("Condition", "L'étudiant à Montréal pourra renouveler sa carte, ___ le demandeur présente une preuve d’adresse.", ["à condition que", "grâce à", "malgré", "pendant"], "à condition que", "« À condition que » exprime une condition nécessaire et demande le subjonctif « présente ».", "La preuve d’adresse est une condition nécessaire."),
    ("Condition", "Vous pouvez emprunter la salle, pourvu que vous la ___ avant 18 h.", ["libériez", "libérerez", "libériez-vous", "avez libérée"], "libériez", "« Pourvu que » est suivi du subjonctif « libériez ».", "La permission dépend d’une condition."),
    ("Condition", "Le remboursement sera accordé à condition que le reçu ___ joint au dossier.", ["soit", "sera", "est", "était"], "soit", "Après « à condition que », le subjonctif « soit » est requis.", "La phrase énonce une condition."),
    ("Condition", "À moins que le train ne ___, nous arriverons avant midi.", ["soit annulé", "sera annulé", "est annulé", "était annulé"], "soit annulé", "« À moins que » est suivi du subjonctif; le « ne » est explétif.", "La locution exprime une exception éventuelle."),
    ("Condition", "Le centre prolongera ses heures d’ouverture pourvu que la demande ___ suffisante.", ["soit", "sera", "est", "était"], "soit", "« Pourvu que » demande le subjonctif « soit ».", "L’ouverture prolongée dépend de la demande."),
    ("Conséquence", "Le boulevard est fermé ; par conséquent, les autobus ___ un détour.", ["empruntent", "emprunteraient", "empruntaient", "emprunter"], "empruntent", "« Par conséquent » introduit un résultat; le présent décrit la déviation actuelle.", "La fermeture entraîne un changement de trajet."),
    ("Conséquence", "Le formulaire était incomplet ; c’est pourquoi le service ___ des précisions.", ["a demandé", "demandera", "demande", "demanderait"], "a demandé", "Le passé composé présente la demande de précisions comme un fait achevé.", "La demande de précisions a suivi le formulaire incomplet."),
    ("Conséquence", "Les demandes ont augmenté, donc la municipalité ___ un second comptoir.", ["ouvrira", "ouvrait", "ouvrirait", "a ouvert"], "ouvrira", "Le futur simple présente la mesure prévue en conséquence de la hausse.", "La hausse entraîne une mesure à venir."),
    ("Conséquence", "La route est glacée ; ainsi, les autobus ___ leur vitesse.", ["réduisent", "réduiront", "réduisaient", "réduire"], "réduisent", "« Ainsi » introduit une conséquence actuelle; le présent convient au contexte.", "La chaussée glacée entraîne une réduction immédiate."),
]


def _generate_curated_pool(level, templates, limit):
    count = 0
    for index, (category, question, options, answer, explanation, hint) in enumerate(templates[:limit], 1):
        prefix = "B1" if level == "B1" else "B2"
        template_id = f"{prefix}_CURATED_{index:03d}"
        if add_q(
            level,
            category,
            template_id,
            f"Complétez : {question}",
            options,
            answer,
            explanation,
            hint,
        ):
            count += 1
    return count


def generate_b1(limit=3000):
    return _generate_curated_pool("B1", B1_QUESTION_TEMPLATES, limit)


B2_QUESTION_TEMPLATES = [
    ("Concession soutenue", "___ les investissements publics soient maintenus, le comité a préconisé une approche pragmatique.", ["quoique", "puisque", "même si", "en raison de"], "quoique", "« Quoique » signifie « bien que » et se construit avec le subjonctif « soient ».", "La concession soutenue est suivie du subjonctif."),
    ("Concession soutenue", "___ les prévisions soient favorables, le comité maintient un suivi serré.", ["quoique", "puisque", "malgré", "en raison de"], "quoique", "« Quoique » introduit une concession et demande le subjonctif « soient ».", "Les prévisions favorables n’annulent pas la précaution prise."),
    ("Concession soutenue", "Bien que la mesure ___ annoncée, son financement reste à confirmer.", ["ait été", "a été", "sera", "était"], "ait été", "Après « bien que », le subjonctif passé « ait été » est requis.", "L’annonce est antérieure, mais la concession reste valable."),
    ("Concession soutenue", "Le programme sera reconduit, ___ son coût demeure élevé.", ["même si", "quoique", "pourvu que", "afin que"], "même si", "« Même si » est suivi de l’indicatif « demeure ».", "Le coût élevé contraste avec la décision de reconduire le programme."),
    ("Concession soutenue", "___ les partenaires aient exprimé des réserves, l’entente a été signée.", ["bien que", "puisque", "malgré", "de sorte que"], "bien que", "« Bien que » se construit avec le subjonctif passé « aient exprimé ».", "Les réserves n’ont pas empêché la signature."),
    ("Subjonctif & Nuances B2", "Le comité maintiendra le financement, pourvu que les objectifs ___ atteints d’ici l’automne.", ["soient", "seront", "sont", "étaient"], "soient", "« Pourvu que » exprime une condition et demande le subjonctif « soient ».", "La réalisation des objectifs est une condition."),
    ("Subjonctif & Nuances B2", "Le contrat sera renouvelé à condition que les deux parties ___ les nouvelles modalités.", ["acceptent", "accepteront", "acceptaient", "ont accepté"], "acceptent", "« À condition que » est suivi du subjonctif « acceptent ».", "Le renouvellement dépend de l’accord des deux parties."),
    ("Subjonctif & Nuances B2", "La réforme entrera en vigueur, à moins que le Parlement ne ___ son adoption.", ["retarde", "retardera", "retardait", "a retardé"], "retarde", "« À moins que » est suivi du subjonctif; le « ne » est explétif.", "La locution présente une exception éventuelle."),
    ("Subjonctif & Nuances B2", "Le comité a approuvé le projet sans que les coûts ___ précisément évalués.", ["aient été", "ont été", "seront", "étaient"], "aient été", "« Sans que » demande le subjonctif; le subjonctif passé marque l’antériorité.", "L’évaluation des coûts n’a pas accompagné l’approbation."),
    ("Subjonctif & Nuances B2", "Les données seront publiées pourvu qu’elles ___ anonymisées.", ["soient", "seront", "sont", "étaient"], "soient", "« Pourvu que » est suivi du subjonctif « soient ».", "L’anonymisation est une condition de publication."),
    ("Articulateurs logiques", "Le ministre a annoncé une baisse des dépenses ; ___, les coûts ont continué d’augmenter.", ["en revanche", "à condition que", "malgré", "afin que"], "en revanche", "« En revanche » marque l’opposition entre la baisse annoncée et la hausse des coûts.", "Repérez le contraste entre les deux propositions."),
    ("Articulateurs logiques", "Les dépenses de fonctionnement ont diminué ; ___, les investissements en formation ont progressé.", ["en revanche", "par conséquent", "à moins que", "quoique"], "en revanche", "« En revanche » oppose l’évolution des dépenses à celle des investissements.", "Les deux tendances vont en sens inverse."),
    ("Articulateurs logiques", "Le rapport présente les résultats ; ___, il formule trois recommandations.", ["par ailleurs", "à condition que", "malgré", "quoique"], "par ailleurs", "« Par ailleurs » ajoute un autre élément au propos.", "La seconde proposition ajoute une information au rapport."),
    ("Articulateurs logiques", "Le projet respecte le budget ; ___, il sera livré avant l’échéance.", ["de surcroît", "à moins que", "en raison de", "quoique"], "de surcroît", "« De surcroît » ajoute un avantage supplémentaire.", "Le respect du budget est complété par un autre résultat positif."),
    ("Articulateurs logiques", "La demande a été déposée après la date limite ; ___, elle ne peut être retenue.", ["par conséquent", "en revanche", "quoique", "à condition que"], "par conséquent", "« Par conséquent » introduit la conséquence du dépôt tardif.", "Le retard explique le rejet de la demande."),
    ("Addition formelle", "La directrice a présenté un rapport ; ___, des mesures supplémentaires ont été proposées.", ["de surcroît", "à moins que", "en raison de", "quoique"], "de surcroît", "« De surcroît » ajoute un élément à l’information précédente.", "Le second fait s’ajoute à la présentation du rapport."),
    ("Addition formelle", "Le plan réduit les délais et, ___, simplifie les démarches des citoyens.", ["en outre", "malgré", "à condition que", "faute de"], "en outre", "« En outre » ajoute une information de même orientation.", "La simplification s’ajoute à la réduction des délais."),
    ("Addition formelle", "La politique prévoit une formation annuelle ; ___, elle offre un soutien aux gestionnaires.", ["de plus", "quoique", "faute de quoi", "à moins que"], "de plus", "« De plus » introduit un élément supplémentaire.", "Le soutien s’ajoute à la formation."),
    ("Addition formelle", "Le comité a consulté les résidents ; ___, il a publié une synthèse des commentaires.", ["par ailleurs", "malgré", "à condition que", "en raison de"], "par ailleurs", "« Par ailleurs » ajoute une action distincte au compte rendu.", "La publication complète la consultation."),
    ("Addition formelle", "Le service offre un accompagnement individuel ; il met ___ à disposition des guides pratiques.", ["également", "pourvu que", "faute de quoi", "quoique"], "également", "« Également » marque l’ajout d’un service.", "Les guides constituent un service supplémentaire."),
    ("Pronoms & Locutions", "Le ministère devait respecter les échéances, ___ les services auraient été interrompus.", ["faute de quoi", "malgré", "à condition que", "en raison de"], "faute de quoi", "« Faute de quoi » annonce la conséquence qui aurait suivi le non-respect des échéances.", "La locution introduit une conséquence négative."),
    ("Pronoms & Locutions", "Les candidats doivent fournir une pièce d’identité, ___ leur demande ne pourra être traitée.", ["à défaut de quoi", "en revanche", "quoique", "afin que"], "à défaut de quoi", "« À défaut de quoi » annonce la conséquence de l’absence du document.", "La demande dépend de la pièce justificative."),
    ("Pronoms & Locutions", "La subvention est accordée sous réserve que les fonds ___ disponibles.", ["soient", "seront", "sont", "étaient"], "soient", "« Sous réserve que » est suivi du subjonctif « soient ».", "L’octroi est soumis à une condition."),
    ("Pronoms & Locutions", "En vertu du règlement, le comité ___ publier les résultats dans les trente jours.", ["doit", "devrait", "devait", "ait dû"], "doit", "« En vertu de » signifie « conformément à »; le présent énonce l’obligation en vigueur.", "Le règlement impose une obligation actuelle."),
    ("Pronoms & Locutions", "Les résultats seront communiqués ___ la période d’évaluation.", ["à l’issue de", "à moins de", "en dépit de", "faute de"], "à l’issue de", "« À l’issue de » signifie « au terme de ».", "La locution situe la communication après la période."),
    ("Discours rapporté", "La porte-parole a indiqué que les négociations ___ la semaine suivante.", ["reprendraient", "reprendront", "reprennent", "reprenaient"], "reprendraient", "Après un verbe introducteur au passé, le futur devient le conditionnel dans le discours indirect.", "La reprise est future par rapport à l’annonce passée."),
    ("Discours rapporté", "Le directeur a confirmé que le comité ___ sa décision la veille.", ["avait rendu", "a rendu", "rendra", "rendrait"], "avait rendu", "Le plus-que-parfait marque une décision antérieure à la confirmation passée.", "La décision a été rendue avant la confirmation."),
    ("Discours rapporté", "Le rapport précise que le taux de participation ___ en hausse depuis janvier.", ["est", "était", "sera", "serait"], "est", "Le présent introducteur maintient le présent pour un constat toujours valable.", "Le rapport décrit une tendance actuelle."),
    ("Discours rapporté", "La ministre a rappelé que le projet ___ déjà été approuvé avant son entrée en fonction.", ["avait", "a", "sera", "aurait"], "avait", "Le plus-que-parfait situe l’approbation avant le rappel et l’entrée en fonction.", "L’approbation est antérieure aux deux événements passés."),
    ("Discours rapporté", "Le porte-parole a promis que le ministère ___ une réponse avant vendredi.", ["fournirait", "fournira", "fournit", "fournissait"], "fournirait", "Le futur dans le passé se transpose au conditionnel après « a promis ».", "La réponse est future par rapport à la promesse passée."),
    ("Pronoms relatifs B2", "La recommandation à ___ le comité fait référence sera étudiée.", ["laquelle", "qui", "dont", "où"], "laquelle", "« Faire référence à » se construit avec « à laquelle » pour reprendre « la recommandation ».", "Le verbe exige la préposition « à »."),
    ("Pronoms relatifs B2", "Les critères selon ___ les demandes sont évaluées figurent dans le guide.", ["lesquels", "lesquelles", "qui", "dont"], "lesquels", "« Selon lesquels » s’accorde avec « les critères », masculin pluriel.", "Accordez le pronom avec « critères »."),
    ("Pronoms relatifs B2", "Les chercheuses ont publié l’étude ___ elles avaient présenté les résultats en avril.", ["dont", "que", "où", "laquelle"], "dont", "« Dont » reprend le complément introduit par « de » : les résultats de l’étude.", "On présente les résultats de l’étude."),
    ("Pronoms relatifs B2", "Les chercheurs ___ la proposition a été retenue participeront à la réunion.", ["dont", "que", "où", "auxquels"], "dont", "« Dont » exprime ici le lien de possession : la proposition des chercheurs.", "La proposition appartient aux chercheurs."),
    ("Pronoms relatifs B2", "La clause en vertu de ___ le paiement sera suspendu figure à la page 12.", ["laquelle", "qui", "dont", "où"], "laquelle", "« En vertu de laquelle » reprend « la clause » au féminin singulier.", "La locution exige « de » et s’accorde avec « clause »."),
]


def generate_b2(limit=3000):
    return _generate_curated_pool("B2", B2_QUESTION_TEMPLATES, limit)


def save_and_index(conn):
    c = conn.cursor()
    c.executemany(
        """
        INSERT INTO questions (
            level, category, template_id, question_text,
            option_a, option_b, option_c, option_d,
            correct_option, explanation, hint, audio_text
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        batch_data,
    )
    c.execute("CREATE INDEX idx_questions_level ON questions(level)")
    c.execute("CREATE INDEX idx_questions_category ON questions(category)")
    c.execute("CREATE INDEX idx_questions_template ON questions(template_id)")
    c.execute(
        "CREATE UNIQUE INDEX idx_questions_template_unique "
        "ON questions(level, category, template_id)"
    )
    conn.commit()


def main():
    seen_questions.clear()
    seen_template_keys.clear()
    batch_data.clear()
    conn = init_db()
    entry_a2_b1 = generate_entry_a2_b1()
    entry_b1_b2 = generate_entry_b1_b2()
    b1_total = generate_b1(limit=3000)
    b2_total = generate_b2(limit=3000)
    save_and_index(conn)
    conn.execute("VACUUM")
    conn.close()
    print(
        f"DB ready: A2_B1_ENTRY={entry_a2_b1}, B1_B2_ENTRY={entry_b1_b2}, "
        f"B1={b1_total}, B2={b2_total}, TOTAL={len(batch_data)}"
    )


if __name__ == "__main__":
    main()
