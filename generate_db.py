import json
import random
import sqlite3

DB_NAME = "tefaq_quebec.db"

seen_questions = set()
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
    if q_text in seen_questions or len(opts) != 4:
        return False
    seen_questions.add(q_text)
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
            q = f"Choisissez le bon verbe : {subj} ___ {obj}."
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
                q = f"Mettez au passé composé ({inf}) : {t.capitalize()}, {subj_str} ___ rapidement."
                if add_q(
                    "A2_B1_ENTRY",
                    "Passé Composé",
                    "ENTRY_A2_PC",
                    q,
                    forms,
                    ans,
                    f"Au passé composé avec 'avoir', la forme correcte est '{ans}'.",
                    "Accordez l'auxiliaire « avoir » avec le sujet.",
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
    ends = [
        "ce travail à temps.",
        "au bureau demain.",
        "la vérité.",
        "réussir l'examen.",
        "à la réunion.",
        "une décision rapide.",
    ]

    count = 0
    for trig in triggers:
        for inf, subj_f, ind_f, fut_f, imp_f in verbs:
            for end in ends:
                if count >= 150:
                    return count
                q = f"Conjuguez correctement ({inf}) : {trig} ___ {end}"
                if add_q(
                    "B1_B2_ENTRY",
                    "Subjonctif Présent",
                    "ENTRY_B1_SUBJ",
                    q,
                    [subj_f, ind_f, fut_f, imp_f],
                    subj_f,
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
    b1_connectors = [
        ("bien que", "malgré", "à cause de", "grâce à", "Subjonctif / Concession", "« Bien que » introduit une proposition avec un verbe conjugué au subjonctif."),
        ("puisque", "donc", "cependant", "pour que", "Cause évidente", "« Puisque » exprime une cause connue ou évidente."),
        ("afin que", "parce que", "tandis que", "dès que", "But", "« Afin que » exprime le but et demande le subjonctif."),
        ("tandis que", "pendant", "enfin", "sinon", "Opposition", "« Tandis que » marque une opposition simultanée entre deux faits."),
        ("à condition que", "sauf si", "même si", "alors que", "Condition", "« À condition que » exprime une condition nécessaire suivie du subjonctif."),
    ]
    b1_scenarios = [
        ("doive renouveler sa carte d'assurance maladie", "il fasse très froid dehors", "la tempête de neige continue"),
        ("veuille obtenir un permis de conduire québécois", "les transports en commun soient en grève", "le trafic sur le pont soit dense"),
        ("cherche un logement quatre et demi", "le loyer augmente chaque année", "le quartier soit très animé"),
        ("prépare son dossier d'immigration", "les délais de traitement soient longs", "tous les documents soient prêts"),
        ("travaille dans une entreprise locale", "l'hiver québécois dure plusieurs mois", "le télétravail soit autorisé"),
        ("étudie le français au cégep", "la session d'automne commence bientôt", "les cours soient intensifs"),
    ]
    return qc_actors, qc_places, b1_connectors, b1_scenarios


def generate_b1(limit=3000):
    actors, places, connectors, scenarios = get_b1_pools()
    times_b1 = ["ce matin", "cette semaine", "cet hiver", "au printemps", "en automne", "aujourd'hui"]
    count = 0
    for act in actors:
        for pl in places:
            for conn, d1, d2, d3, topic, exp in connectors:
                for clause1, clause2, clause3 in scenarios:
                    for tm in times_b1:
                        if count >= limit:
                            return count
                        q_text = f"Complétez : {tm.capitalize()}, {act.lower()} {pl} {clause1}, ___ {clause2}."
                        audio = f"{tm.capitalize()}, {act.lower()} {pl} {clause1}, {conn} {clause2}."
                        if add_q("B1", topic, "B1_QC_CONN", q_text, [conn, d1, d2, d3], conn, exp, f"Catégorie : {topic}.", audio):
                            count += 1
                        if count >= limit:
                            return count
                        q_text2 = f"Choisissez le mot juste : {act} {pl} {clause1}, ___ {clause3} ({tm})."
                        audio2 = f"{act} {pl} {clause1}, {conn} {clause3} {tm}."
                        if add_q("B1", topic, "B1_QC_CTX", q_text2, [conn, d1, d2, d3], conn, exp, f"Catégorie : {topic}.", audio2):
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
    b2_structures = [
        ("pourvu que", "sans que", "de crainte que", "à moins que", "Subjonctif & Nuances B2", "« Pourvu que » exprime une condition indispensable accompagnée du subjonctif."),
        ("quoique", "alors que", "tandis que", "dès lors que", "Concession soutenue", "« Quoique » (en un mot) signifie « bien que » et régit le subjonctif."),
        ("en revanche", "par conséquent", "en outre", "de surcroît", "Articulateurs logiques", "« En revanche » introduit une opposition ou une compensation nuancée."),
        ("de surcroît", "néanmoins", "toutefois", "en définitive", "Addition formelle", "« De surcroît » ajoute un argument supplémentaire dans un registre soutenu."),
        ("faute de quoi", "sans quoi", "auquel cas", "duquel", "Pronoms & Locutions", "« Faute de quoi » signifie « si cela n'est pas fait » dans un contexte administratif."),
    ]
    b2_clauses = [
        ("a souligné l'importance de la concertation", "les objectifs soient atteints d'ici l'automne", "les budgets demeurent strictement encadrés"),
        ("a préconisé une approche pragmatique", "les parties prenantes parviennent à un consensus", "la productivité connaisse une hausse durable"),
        ("a mis en garde contre les retards", "les investissements publics soient maintenus", "la transparence administrative soit garantie"),
        ("a salué les initiatives locales", "les normes environnementales soient respectées", "le financement demeure accessible aux PME"),
        ("a exigé une révision approfondie", "les délais réglementaires puissent être réduits", "les citoyens bénéficient de services efficaces"),
    ]
    return b2_subjects, b2_contexts, b2_structures, b2_clauses


def generate_b2(limit=3000):
    subjects, contexts, structures, clauses = get_b2_pools()
    times_b2 = ["hier matin", "cette semaine", "récemment", "ce trimestre", "lundi dernier", "au cours du mois"]
    count = 0
    for subj in subjects:
        for ctx in contexts:
            for conn, d1, d2, d3, topic, exp in structures:
                for main_act, res1, res2 in clauses:
                    for tm in times_b2:
                        if count >= limit:
                            return count
                        q1 = f"Complétez le discours ({tm}) : {subj} {main_act} {ctx}, ___ {res1}."
                        aud1 = f"{tm.capitalize()}, {subj.lower()} {main_act} {ctx}, {conn} {res1}."
                        if add_q("B2", topic, "B2_PRO_MEDIA", q1, [conn, d1, d2, d3], conn, exp, f"Registre soutenu : {topic}.", aud1):
                            count += 1
                        if count >= limit:
                            return count
                        q2 = f"Sélectionnez l'articulateur approprié : {subj} {main_act} ({tm}) {ctx}, ___ {res2}."
                        aud2 = f"{subj} {main_act} {tm} {ctx}, {conn} {res2}."
                        if add_q("B2", topic, "B2_ADV_GRAM", q2, [conn, d1, d2, d3], conn, exp, f"Registre soutenu : {topic}.", aud2):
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
    conn.commit()


def main():
    seen_questions.clear()
    batch_data.clear()
    conn = init_db()
    entry_a2_b1 = generate_entry_a2_b1()
    entry_b1_b2 = generate_entry_b1_b2()
    b1_total = generate_b1(limit=3000)
    b2_total = generate_b2(limit=3000)
    save_and_index(conn)
    conn.close()
    print(
        f"DB ready: A2_B1_ENTRY={entry_a2_b1}, B1_B2_ENTRY={entry_b1_b2}, "
        f"B1={b1_total}, B2={b2_total}, TOTAL={len(batch_data)}"
    )


if __name__ == "__main__":
    main()
