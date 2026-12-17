import sqlite3
import json
import random

DB_NAME = "quebec_french.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DROP TABLE IF EXISTS questions")
    c.execute("DROP TABLE IF EXISTS users")
    c.execute("DROP TABLE IF EXISTS user_progress")
    
    c.execute('''CREATE TABLE questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        level TEXT NOT NULL,
        topic TEXT NOT NULL,
        template_id TEXT NOT NULL,
        question TEXT NOT NULL UNIQUE,
        options TEXT NOT NULL,
        answer TEXT NOT NULL,
        explanation TEXT NOT NULL,
        audio_text TEXT
    )''')
    
    c.execute('''CREATE TABLE users (
        username TEXT PRIMARY KEY,
        password_hash TEXT NOT NULL,
        current_level TEXT DEFAULT 'A2',
        b1_lesson INTEGER DEFAULT 1,
        b2_lesson INTEGER DEFAULT 1,
        b1_exam_passed INTEGER DEFAULT 0,
        syrup_liters REAL DEFAULT 0.0,
        leaves_left INTEGER DEFAULT 5,
        last_leaf_reset TEXT
    )''')
    
    c.execute('''CREATE TABLE user_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        question_id INTEGER NOT NULL,
        topic TEXT NOT NULL,
        correct_count INTEGER DEFAULT 0,
        wrong_count INTEGER DEFAULT 0,
        last_seen TEXT
    )''')
    conn.commit()
    return conn
seen_questions = set()
batch_data = []

def add_q(level, topic, tpl_id, q_text, opts, ans, exp, audio=None):
    if q_text in seen_questions:
        return False
    seen_questions.add(q_text)
    random.shuffle(opts)
    batch_data.append((level, topic, tpl_id, q_text, json.dumps(opts, ensure_ascii=False), ans, exp, audio))
    return True

def generate_placement_a2():
    subjects = [
        ("Je", "suis", "ai", "vais", "fais"), ("Tu", "es", "as", "vas", "fais"),
        ("Il", "est", "a", "va", "fait"), ("Elle", "est", "a", "va", "fait"),
        ("Nous", "sommes", "avons", "allons", "faisons"), ("Vous", "êtes", "avez", "allez", "faites"),
        ("Ils", "sont", "ont", "vont", "font"), ("Elles", "sont", "ont", "vont", "font")
    ]
    places_a2 = [
        ("à la bibliothèque", "pour étudier"), ("au supermarché", "pour acheter du pain"),
        ("à la pharmacie", "pour chercher des médicaments"), ("au cinéma", "avec des amis"),
        ("à l'aéroport", "pour prendre l'avion"), ("au parc", "pour marcher"),
        ("à l'école", "tous les matins"), ("au restaurant", "ce soir"),
        ("à la banque", "pour déposer un chèque"), ("au musée", "ce week-end")
    ]
    objects_a2 = [
        ("un livre intéressant", "avoir"), ("du sport", "faire"), ("très fatigué(e)", "être"),
        ("une voiture bleue", "avoir"), ("la cuisine", "faire"), ("en retard", "être"),
        ("deux frères", "avoir"), ("du vélo", "faire"), ("content(e)", "être"),
        ("beaucoup de travail", "avoir"), ("les courses", "faire"), ("prêt(e)", "être")
    ]
    count = 0
    for subj, v_etre, v_avoir, v_aller, v_faire in subjects:
        for place, reason in places_a2:
            if count >= 800: break
            q = f"Complétez : {subj} ___ {place} {reason}."
            if add_q("PLACEMENT_A2", "Verbe Aller", "A2_ALLER", q, [v_aller, v_etre, v_avoir, v_faire], v_aller, f"Le verbe 'aller' avec '{subj}' se conjugue '{v_aller}'."):
                count += 1
        for obj, v_type in objects_a2:
            if count >= 800: break
            ans = v_avoir if v_type == "avoir" else (v_faire if v_type == "faire" else v_etre)
            q = f"Choisissez le bon verbe : {subj} ___ {obj}."
            if add_q("PLACEMENT_A2", f"Verbe {v_type.capitalize()}", f"A2_{v_type.upper()}", q, [v_etre, v_avoir, v_aller, v_faire], ans, f"On utilise le verbe '{v_type}' ({ans}) dans ce contexte."):
                count += 1
    return count
def fill_a2_and_generate_b1(current_a2):
    times = ["hier soir", "la semaine dernière", "ce matin", "lundi passé", "l'été dernier", "avant-hier", "le mois dernier", "en 2023", "dimanche matin", "vendredi soir"]
    verbs_pc = [
        ("manger", "ai mangé", "a mangé", "avons mangé", "ont mangé"),
        ("finir", "ai fini", "a fini", "avons fini", "ont fini"),
        ("vendre", "ai vendu", "a vendu", "avons vendu", "ont vendu"),
        ("choisir", "ai choisi", "a choisi", "avons choisi", "ont choisi"),
        ("regarder", "ai regardé", "a regardé", "avons regardé", "ont regardé"),
        ("écouter", "ai écouté", "a écouté", "avons écouté", "ont écouté")
    ]
    subjs_pc = [("J'", 1), ("Il", 2), ("Elle", 2), ("Nous", 3), ("Ils", 4), ("Elles", 4), ("Marc", 2), ("Sophie", 2), ("Mes parents", 4), ("Mon ami", 2)]
    
    for t in times:
        for inf, c1, c2, c3, c4 in verbs_pc:
                       for s, idx in subjs_pc:
                if current_a2 >= 800:
                    break
                forms = [c1, c2, c3, c4]
                ans = forms[idx - 1]
                subj_str = "j'" if s == "J'" else s.lower()
                q = f"Mettez au passé composé ({inf}) : {t.capitalize()}, {subj_str} ___ rapidement."
                if add_q("PLACEMENT_A2", "Passé Composé", "A2_PC", q, forms, ans, f"Au passé composé avec 'avoir', la forme correcte est '{ans}'."):
                    current_a2 += 1


    b1_triggers = ["Il faut que", "Je souhaite que", "Il est essentiel que", "Bien que", "Pour que", "Il est rare que", "Je doute que", "Avant que", "Il vaut mieux que", "Je préfère que"]
    b1_verbs = [
        ("faire", "tu fasses", "tu fais", "tu feras", "tu faisais"),
        ("aller", "il aille", "il va", "il ira", "il allait"),
        ("savoir", "nous sachions", "nous savons", "nous saurons", "nous savions"),
        ("pouvoir", "vous puissiez", "vous pouvez", "vous pourrez", "vous pouviez"),
        ("venir", "ils viennent", "ils viennent", "ils viendront", "ils venaient"),
        ("prendre", "elle prenne", "elle prend", "elle prendra", "elle prenait")
    ]
    b1_ends = ["ce travail à temps.", "au bureau demain.", "la vérité.", "réussir l'examen.", "à la réunion.", "une décision rapide."]
    
    b1_count = 0
    for trig in b1_triggers:
        for inf, subj_f, ind_f, fut_f, imp_f in b1_verbs:
            for end in b1_ends:
                if b1_count >= 300: break
                if inf == "venir": continue
                q = f"Conjuguez correctement ({inf}) : {trig} ___ {end}"
                if add_q("PLACEMENT_B1", "Subjonctif Présent", "B1_SUBJ", q, [subj_f, ind_f, fut_f, imp_f], subj_f, f"L'expression '{trig}' exige le subjonctif ({subj_f})."):
                    b1_count += 1
    return current_a2, b1_count

def get_b1_pools():
    qc_actors = [
        "L'étudiant", "La chercheuse", "Mon collègue", "Notre voisine", "Le technicien",
        "La gestionnaire", "Un résident", "Une infirmière", "Le chauffeur", "La commerçante",
        "Mon frère", "Ma sœur", "L'employé", "La stagiaire", "Un citoyen", "Une bénévole",
        "Le conseiller", "La représentante", "L'enseignant", "La bibliothécaire"
    ]
    qc_places = [
        "à Montréal", "à Québec", "à Laval", "à Gatineau", "à Sherbrooke",
        "au Saguenay", "à Trois-Rivières", "en Estrie", "en Mauricie", "dans les Laurentides",
        "à la SAAQ", "à la RAMQ", "au cégep", "à l'université", "au dépanneur",
        "à la cabane à sucre", "au métro Berri-UQAM", "sur le plateau Mont-Royal", "à Saint-Georges", "en Beauce"
    ]
    b1_connectors = [
        ("bien que", "malgré", "à cause de", "grâce à", "Subjonctif / Concession", "« Bien que » introduit une proposition avec un verbe conjugué au subjonctif."),
        ("puisque", "donc", "cependant", "pour que", "Cause évidente", "« Puisque » exprime une cause connue ou évidente."),
        ("afin que", "parce que", "tandis que", "dès que", "But", "« Afin que » exprime le but et demande le subjonctif."),
        ("tandis que", "pendant", "enfin", "sinon", "Opposition", "« Tandis que » marque une opposition simultanée entre deux faits."),
        ("à condition que", "sauf si", "même si", "alors que", "Condition", "« À condition que » exprime une condition nécessaire suivie du subjonctif.")
    ]
    b1_scenarios = [
        ("doive renouveler sa carte d'assurance maladie", "il fasse très froid dehors", "la tempête de neige continue"),
        ("veuille obtenir un permis de conduire québécois", "les transports en commun soient en grève", "le trafic sur le pont soit dense"),
        ("cherche un logement quatre et demi", "le loyer augmente chaque année", "le quartier soit très animé"),
        ("prépare son dossier d'immigration", "les délais de traitement soient longs", "tous les documents soient prêts"),
        ("travaille dans une entreprise locale", "l'hiver québécois dure plusieurs mois", "le télétravail soit autorisé"),
        ("étudie le français au cégep", "la session d'automne commence bientôt", "les cours soient intensifs"),
        ("achete des produits d'érable", "le printemps arrive enfin", "les touristes visitent la région"),
        ("prenne l'autobus chaque matin", "la chaussée soit glissante", "le service reste ponctuel"),
        ("visite le Vieux-Québec", "la pluie tombe sans arrêt", "les rues soient bondées"),
        ("participe à une réunion d'équipe", "le projet avance rapidement", "tout le monde soit d'accord")
    ]
    return qc_actors, qc_places, b1_connectors, b1_scenarios

def generate_b1_30k():
    actors, places, connectors, scenarios = get_b1_pools()
    times_b1 = ["ce matin", "cette semaine", "cet hiver", "au printemps", "en automne", "aujourd'hui", "en ce moment", "cette année"]
    count = 0
    for act in actors:
        for pl in places:
            for conn, d1, d2, d3, topic, exp in connectors:
                for clause1, clause2, clause3 in scenarios:
                    for tm in times_b1:
                        if count >= 30000:
                            return count
                        q_text = f"Complétez : {tm.capitalize()}, {act.lower()} {pl} {clause1}, ___ {clause2}."
                        audio = f"{tm.capitalize()}, {act.lower()} {pl} {clause1}, {conn} {clause2}."
                        if add_q("B1", topic, "B1_QC_CONN", q_text, [conn, d1, d2, d3], conn, exp, audio):
                            count += 1
                        if count >= 30000:
                            return count
                        q_text2 = f"Choisissez le mot juste : {act} {pl} {clause1}, ___ {clause3} ({tm})."
                        audio2 = f"{act} {pl} {clause1}, {conn} {clause3} {tm}."
                        if add_q("B1", topic, "B1_QC_CTX", q_text2, [conn, d1, d2, d3], conn, exp, audio2):
                            count += 1
    return count
def get_b2_pools():
    b2_subjects = [
        "Le ministre de l'Économie", "La porte-parole syndicale", "Le conseil d'administration",
        "La directrice générale", "L'économiste en chef", "La commissaire à la langue",
        "Le porte-parole municipal", "La chercheuse universitaire", "Le comité consultatif",
        "L'analyste politique", "La présidente de l'assemblée", "Le vérificateur général",
        "La représentante patronale", "Le porte-parole gouvernemental", "L'urbaniste principal",
        "La spécialiste en environnement", "Le PDG de l'entreprise", "La journaliste d'enquête",
        "Le recteur de l'université", "La déléguée régionale"
    ]
    b2_contexts = [
        "lors d'un point de presse à Québec", "dans un rapport publié par Radio-Canada",
        "au cours d'une commission parlementaire", "dans le cadre de la transition énergétique",
        "face à la pénurie de main-d'œuvre qualifiée", "durant les négociations collectives",
        "à la suite des recommandations de l'OQLF", "concernant les infrastructures de transport collectif",
        "en matière de développement durable au Québec", "selon les dernières données de l'Institut de la statistique",
        "dans une entrevue accordée au Devoir", "lors du sommet économique de Montréal",
        "au sujet de la réforme du système de santé", "dans le contexte de l'inflation actuelle",
        "pour stimuler l'innovation technologique régionale", "en réponse aux préoccupations des municipalités",
        "durant le colloque sur l'intelligence artificielle", "à l'occasion du bilan annuel de la société d'État",
        "dans le cadre du plan d'action gouvernemental", "selon les critères d'admissibilité établis"
    ]
    b2_structures = [
        ("pourvu que", "sans que", "de crainte que", "à moins que", "Subjonctif & Nuances B2", "« Pourvu que » exprime une condition indispensable accompagnée du subjonctif."),
        ("quoique", "alors que", "tandis que", "dès lors que", "Concession soutenue", "« Quoique » (en un mot) signifie « bien que » et régit le subjonctif."),
        ("en revanche", "par conséquent", "en outre", "de surcroît", "Articulateurs logiques", "« En revanche » introduit une opposition ou une compensation nuancée."),
        ("de surcroît", "néanmoins", "toutefois", "en définitive", "Addition formelle", "« De surcroît » ajoute un argument supplémentaire dans un registre soutenu."),
        ("faute de quoi", "sans quoi", "auquel cas", "duquel", "Pronoms & Locutions", "« Faute de quoi » signifie « si cela n'est pas fait » dans un contexte administratif.")
    ]
    b2_clauses = [
        ("a souligné l'importance de la concertation", "les objectifs soient atteints d'ici l'automne", "les budgets demeurent strictement encadrés"),
        ("a préconisé une approche pragmatique", "les parties prenantes parviennent à un consensus", "la productivité connaisse une hausse durable"),
        ("a mis en garde contre les retards", "les investissements publics soient maintenus", "la transparence administrative soit garantie"),
        ("a salué les initiatives locales", "les normes environnementales soient respectées", "le financement demeure accessible aux PME"),
        ("a exigé une révision approfondie", "les délais réglementaires puissent être réduits", "les citoyens bénéficient de services efficaces"),
        ("a plaidé en faveur d'une réforme", "les ressources humaines soient mieux réparties", "la compétitivité régionale soit préservée"),
        ("a annoncé de nouvelles mesures", "les entreprises s'adaptent aux normes numériques", "les régions éloignées soient mieux desservies"),
        ("a nuancé les prévisions économiques", "le taux d'emploi reste stable ce trimestre", "les exportations poursuivent leur croissance")
    ]
    return b2_subjects, b2_contexts, b2_structures, b2_clauses
def generate_b2_30k():
    subjects, contexts, structures, clauses = get_b2_pools()
    times_b2 = [
        "hier matin", "cette semaine", "récemment", "ce trimestre",
        "lundi dernier", "au cours du mois", "en début de séance", "cette année",
        "lors de la dernière assemblée", "aujourd'hui même"
    ]
    count = 0
    for subj in subjects:
        for ctx in contexts:
            for conn, d1, d2, d3, topic, exp in structures:
                for main_act, res1, res2 in clauses:
                    for tm in times_b2:
                        if count >= 30000:
                            return count
                        q1 = f"Complétez le discours ({tm}) : {subj} {main_act} {ctx}, ___ {res1}."
                        aud1 = f"{tm.capitalize()}, {subj.lower()} {main_act} {ctx}, {conn} {res1}."
                        if add_q("B2", topic, "B2_PRO_MEDIA", q1, [conn, d1, d2, d3], conn, exp, aud1):
                            count += 1
                        if count >= 30000:
                            return count
                        q2 = f"Sélectionnez l'articulateur approprié : {subj} {main_act} ({tm}) {ctx}, ___ {res2}."
                        aud2 = f"{subj} {main_act} {tm} {ctx}, {conn} {res2}."
                        if add_q("B2", topic, "B2_ADV_GRAM", q2, [conn, d1, d2, d3], conn, exp, aud2):
                            count += 1
    return count
def save_and_index(conn):
    c = conn.cursor()
    c.executemany('''INSERT INTO questions 
        (level, topic, template_id, question, options, answer, explanation, audio_text) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', batch_data)
    
    c.execute("CREATE INDEX idx_questions_level ON questions(level)")
    c.execute("CREATE INDEX idx_questions_topic ON questions(topic)")
    c.execute("CREATE INDEX idx_progress_user ON user_progress(username)")
    conn.commit()

def main():
    print("ბაზის ინიციალიზაცია...")
    conn = init_db()
    
    a2_init = generate_placement_a2()
    a2_total, b1_place_total = fill_a2_and_generate_b1(a2_init)
    print(f"PLACEMENT_A2: {a2_total} | PLACEMENT_B1: {b1_place_total}")
    
    b1_total = generate_b1_30k()
    print(f"B1: {b1_total}")
    
    b2_total = generate_b2_30k()
    print(f"B2: {b2_total}")
    
    print("მონაცემების შენახვა ბაზაში...")
    save_and_index(conn)
    conn.close()
    print(f"დასრულდა! სულ ჩაიწერა {len(batch_data)} უნიკალური კითხვა ფაილში {DB_NAME}.")

if __name__ == "__main__":
    main()
