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


def generate_entry_a2_b1():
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
        ("à la bibliothèque", "pour étudier"),
        ("au supermarché", "pour acheter du pain"),
        ("à la pharmacie", "pour chercher des médicaments"),
        ("au cinéma", "avec des amis"),
        ("à l'aéroport", "pour prendre l'avion"),
        ("au parc", "pour marcher"),
        ("à l'école", "tous les matins"),
        ("au restaurant", "ce soir"),
        ("à la banque", "pour déposer un chèque"),
        ("au musée", "ce week-end"),
    ]
    objects = [
        ("un livre intéressant", "avoir"),
        ("du sport", "faire"),
        ("très fatigué(e)", "être"),
        ("une voiture bleue", "avoir"),
        ("la cuisine", "faire"),
        ("en retard", "être"),
        ("deux frères", "avoir"),
        ("du vélo", "faire"),
        ("content(e)", "être"),
        ("beaucoup de travail", "avoir"),
        ("les courses", "faire"),
        ("prêt(e)", "être"),
    ]

    count = 0
    for subj, v_etre, v_avoir, v_aller, v_faire in subjects:
        for place, reason in places:
            if count >= 200:
                break
            q = f"Complétez : {subj} ___ {place} {reason}."
            if add_q(
                "A2_B1_ENTRY",
                "Verbe Aller",
                "ENTRY_A2_ALLER",
                q,
                [v_aller, v_etre, v_avoir, v_faire],
                v_aller,
                f"Le verbe 'aller' avec '{subj}' se conjugue '{v_aller}'.",
                "Choisissez la conjugaison du verbe « aller ».",
            ):
                count += 1

        for obj, v_type in objects:
            if count >= 200:
                break
            ans = v_avoir if v_type == "avoir" else (v_faire if v_type == "faire" else v_etre)
            subject_text = "J'" if subj == "Je" and v_type == "avoir" else subj
            blank = "___" if subject_text == "J'" else " ___"
            q = f"Choisissez le bon verbe : {subject_text}{blank} {obj}."
            if add_q(
                "A2_B1_ENTRY",
                f"Verbe {v_type.capitalize()}",
                f"ENTRY_A2_{v_type.upper()}",
                q,
                [v_etre, v_avoir, v_aller, v_faire],
                ans,
                f"On utilise le verbe '{v_type}' ({ans}) dans ce contexte.",
                f"Pensez à l'auxiliaire/verbe « {v_type} ».",
            ):
                count += 1

    times = ["hier soir", "la semaine dernière", "ce matin", "lundi passé", "l'été dernier"]
    verbs_pc = [
        ("manger", "ai mangé", "a mangé", "avons mangé", "ont mangé"),
        ("finir", "ai fini", "a fini", "avons fini", "ont fini"),
        ("vendre", "ai vendu", "a vendu", "avons vendu", "ont vendu"),
        ("choisir", "ai choisi", "a choisi", "avons choisi", "ont choisi"),
    ]
    subjs_pc = [("J'", 1), ("Il", 2), ("Elle", 2), ("Nous", 3), ("Ils", 4), ("Elles", 4)]
    for t in times:
        for inf, c1, c2, c3, c4 in verbs_pc:
            for s, idx in subjs_pc:
                if count >= 300:
                    return count
                forms = [c1, c2, c3, c4]
                ans = forms[idx - 1]
                subj_str = "j'" if s == "J'" else s.lower()
                blank = "___" if s == "J'" else " ___"
                q = f"Mettez au passé composé ({inf}) : {t.capitalize()}, {subj_str}{blank} rapidement."
                if add_q(
                    "A2_B1_ENTRY",
                    "Passé Composé",
                    f"ENTRY_A2_PC_{inf.upper()}",
                    q,
                    forms,
                    ans,
                    f"Au passé composé, l'auxiliaire « avoir » se conjugue avec le sujet : « {ans} ».",
                    "Conjuguez l'auxiliaire « avoir » avec le sujet.",
                ):
                    count += 1
    return count


def generate_entry_b1_b2():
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
    for trig in triggers:
        for inf, subj_f, ind_f, fut_f, imp_f in verbs:
            for end in ends_by_verb[inf]:
                if count >= 150:
                    return count
                subject = subj_f.split(" ", 1)[0]
                question_trigger = trig[:-3] + "qu'" if subject in {"il", "elle"} and trig.endswith("que") else trig
                subject_prefix = subject if question_trigger.endswith("'") else f" {subject}"
                forms = [form.split(" ", 1)[1] for form in (subj_f, ind_f, fut_f, imp_f)]
                q = f"Conjuguez correctement ({inf}) : {question_trigger}{subject_prefix} ___ {end}"
                if add_q(
                    "B1_B2_ENTRY",
                    "Subjonctif Présent",
                    f"ENTRY_B1_SUBJ_{inf.upper()}",
                    q,
                    forms,
                    forms[0],
                    f"L'expression '{trig}' exige le subjonctif ({subj_f}).",
                    "Cette locution déclenche le subjonctif présent.",
                ):
                    count += 1
    return count


def get_b1_pools():
    qc_actors = [
        "L'étudiant", "La chercheuse", "Mon collègue", "Notre voisine",
        "Le technicien", "La gestionnaire", "Un résident", "Une infirmière",
        "Le chauffeur", "La commerçante", "Mon frère", "Ma sœur",
    ]
    qc_places = [
        "à Montréal", "à Québec", "à Laval", "à Gatineau",
        "à Sherbrooke", "au Saguenay", "à Trois-Rivières", "en Estrie",
        "à la SAAQ", "à la RAMQ", "au cégep", "à l'université",
    ]
    b1_templates = [
        (
            "bien que",
            "{time}, ___ la météo soit incertaine, {actor} {place} maintient la sortie.",
            ["bien que", "parce que", "malgré", "pendant"],
            "Subjonctif / Concession",
            "« Bien que » introduit une concession et se construit avec le subjonctif (« soit »).",
        ),
        (
            "puisque",
            "{time}, ___ le bureau est fermé, {actor} {place} reporte sa visite.",
            ["puisque", "bien que", "malgré", "pendant"],
            "Cause évidente",
            "« Puisque » introduit une cause présentée comme connue et se construit ici avec l’indicatif (« est »).",
        ),
        (
            "afin que",
            "{time}, {actor} {place} prolonge les heures d’ouverture, ___ les résidents puissent renouveler leur carte.",
            ["afin que", "parce que", "malgré", "pendant"],
            "But",
            "« Afin que » exprime le but et se construit avec le subjonctif (« puissent »).",
        ),
        (
            "tandis que",
            "{time}, {actor} {place} prend l’autobus, ___ sa collègue marche jusqu’au travail.",
            ["tandis que", "à cause de", "malgré", "pendant"],
            "Opposition",
            "« Tandis que » relie ici deux propositions à l’indicatif et marque leur opposition.",
        ),
        (
            "à condition que",
            "{time}, {actor} {place} pourra renouveler sa carte, ___ le demandeur présente une preuve d’adresse.",
            ["à condition que", "grâce à", "malgré", "pendant"],
            "Condition",
            "« À condition que » exprime une condition nécessaire et se construit avec le subjonctif.",
        ),
    ]
    return qc_actors, qc_places, b1_templates


def generate_b1(limit=3000):
    actors, places, templates = get_b1_pools()
    times_b1 = ["ce matin", "cette semaine", "cet hiver", "au printemps", "en automne", "aujourd'hui"]
    count = 0
    for act in actors:
        for pl in places:
            for conn, template, options, topic, exp in templates:
                for tm in times_b1:
                    if count >= limit:
                        return count
                    q_text = "Complétez : " + template.format(
                        time=tm.capitalize(), actor=act.lower(), place=pl
                    )
                    audio = q_text.replace("___", conn)
                    if add_q(
                        "B1", topic, f"B1_QC_CONN_{conn.upper().replace(' ', '_')}", q_text, options, conn, exp,
                        f"Catégorie : {topic}.", audio
                    ):
                        count += 1
    return count


def get_b2_pools():
    b2_subjects = [
        "Le ministre de l'Économie", "La porte-parole syndicale", "Le conseil d'administration",
        "La directrice générale", "L'économiste en chef", "La commissaire à la langue",
        "Le porte-parole municipal", "La chercheuse universitaire", "Le comité consultatif",
        "L'analyste politique", "La présidente de l'assemblée", "Le vérificateur général",
    ]
    b2_contexts = [
        "lors d'un point de presse à Québec", "dans un rapport publié par Radio-Canada",
        "au cours d'une commission parlementaire", "dans le cadre de la transition énergétique",
        "face à la pénurie de main-d'œuvre qualifiée", "durant les négociations collectives",
        "à la suite des recommandations de l'OQLF", "concernant les infrastructures de transport collectif",
    ]
    b2_templates = [
        (
            "pourvu que",
            "{time}, {subject} a exigé une révision approfondie {context}, ___ les objectifs soient atteints d’ici l’automne.",
            ["pourvu que", "sans que", "de crainte que", "à moins que"],
            "Subjonctif & Nuances B2",
            "« Pourvu que » exprime ici une condition indispensable et se construit avec le subjonctif (« soient »).",
        ),
        (
            "quoique",
            "{time}, ___ les investissements publics soient maintenus, {subject} a préconisé une approche pragmatique {context}.",
            ["quoique", "puisque", "même si", "en raison de"],
            "Concession soutenue",
            "« Quoique » signifie « bien que » et se construit avec le subjonctif (« soient »).",
        ),
        (
            "en revanche",
            "{time}, {subject} a annoncé une baisse des dépenses {context} ; ___, les coûts ont continué d’augmenter.",
            ["en revanche", "à condition que", "malgré", "afin que"],
            "Articulateurs logiques",
            "« En revanche » introduit une opposition entre la baisse annoncée et la hausse des coûts.",
        ),
        (
            "de surcroît",
            "{time}, {subject} a présenté un rapport {context} ; ___, des mesures supplémentaires ont été proposées.",
            ["de surcroît", "à moins que", "en raison de", "quoique"],
            "Addition formelle",
            "« De surcroît » ajoute un élément supplémentaire à l’information précédente.",
        ),
        (
            "faute de quoi",
            "{time}, {subject} a dû respecter les échéances {context}, ___ les services auraient été interrompus.",
            ["faute de quoi", "malgré", "à condition que", "en raison de"],
            "Pronoms & Locutions",
            "« Faute de quoi » annonce la conséquence qui aurait résulté du non-respect de l’échéance.",
        ),
    ]
    return b2_subjects, b2_contexts, b2_templates


def generate_b2(limit=3000):
    subjects, contexts, templates = get_b2_pools()
    times_b2 = ["hier matin", "cette semaine", "récemment", "ce trimestre", "lundi dernier", "au cours du mois"]
    count = 0
    for subj in subjects:
        for ctx in contexts:
            for conn, template, options, topic, exp in templates:
                for tm in times_b2:
                    if count >= limit:
                        return count
                    q_text = "Complétez le discours : " + template.format(
                        time=tm.capitalize(), subject=subj.lower(), context=ctx
                    )
                    audio = q_text.replace("___", conn)
                    if add_q(
                        "B2", topic, f"B2_PRO_MEDIA_{conn.upper().replace(' ', '_')}", q_text, options, conn, exp,
                        f"Registre soutenu : {topic}.", audio
                    ):
                        count += 1
    return count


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
