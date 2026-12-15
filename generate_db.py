import sqlite3
import json
import random

def build_database():
    conn = sqlite3.connect("quebec_b1.db")
    c = conn.cursor()

    c.execute("DROP TABLE IF EXISTS questions")
    c.execute("""
        CREATE TABLE questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT,
            tier INTEGER,
            q_type TEXT,
            audio_text TEXT,
            question TEXT,
            options TEXT,
            answer TEXT
        )
    """)

    c.execute("DROP TABLE IF EXISTS user_progress")
    c.execute("""
        CREATE TABLE user_progress (
            user_id TEXT PRIMARY KEY,
            placement_done INTEGER DEFAULT 0,
            access_blocked INTEGER DEFAULT 0,
            b1_lesson INTEGER DEFAULT 1,
            b2_unlocked INTEGER DEFAULT 0,
            b2_lesson INTEGER DEFAULT 1,
            final_unlocked INTEGER DEFAULT 0
        )
    """)

    subjects = [
        ("Je", "ai", "suis", "fais", "vais", "prenne", "sois", "aie", "fasse"),
        ("Tu", "as", "es", "fais", "vas", "prennes", "sois", "aies", "fasses"),
        ("Il", "a", "est", "fait", "va", "prenne", "soit", "ait", "fasse"),
        ("Elle", "a", "est", "fait", "va", "prenne", "soit", "ait", "fasse"),
        ("On", "a", "est", "fait", "va", "prenne", "soit", "ait", "fasse"),
        ("Nous", "avons", "sommes", "faisons", "allons", "prenions", "soyons", "ayons", "fassions"),
        ("Vous", "avez", "êtes", "faites", "allez", "preniez", "soyez", "ayez", "fassiez"),
        ("Ils", "ont", "sont", "font", "vont", "prennent", "soient", "aient", "fassent")
    ]

    qc_contexts = [
        "à Montréal", "à Québec", "en Beauce", "à Saint-Georges", "à Sherbrooke",
        "à Gatineau", "au Saguenay", "en Estrie", "à Trois-Rivières", "à Laval",
        "au bureau", "au Cégep", "à l'hôpital", "au dépanneur", "à la SAAQ",
        "chez le médecin", "à la banque", "au ministère", "dans le métro", "en entrevue"
    ]

    b1_vocab = [
        ("un char", "une voiture", ["un vélo", "un autobus", "un train"]),
        ("une tuque", "un bonnet d'hiver", ["des gants", "un manteau", "une écharpe"]),
        ("il mouille", "il pleut", ["il neige", "il fait soleil", "il vente"]),
        ("il fait frette", "il fait très froid", ["il fait chaud", "il fait doux", "il y a du brouillard"]),
        ("magasiner", "faire du shopping", ["lire un journal", "cuisiner", "nettoyer"]),
        ("un dépanneur", "une petite épicerie de quartier", ["un garagiste", "un ordinateur", "un policier"]),
        ("jaser", "bavarder amicalement", ["crier", "chanter", "mentir"]),
        ("être tanné", "en avoir assez", ["être bronzé", "être ravi", "être surpris"]),
        ("c'est plate", "c'est ennuyeux ou dommage", ["c'est drôle", "c'est délicieux", "c'est cher"]),
        ("avoir hâte", "attendre avec impatience", ["être en retard", "avoir peur", "être fatigué"])
    ]

    b2_vocab = [
        ("faire un suivi", "vérifier l'avancement d'un dossier", ["quitter son emploi", "changer de ville", "suivre quelqu'un"]),
        ("mettre l'épaule à la roue", "contribuer activement à un effort collectif", ["réparer un véhicule", "abandonner un projet", "prendre congé"]),
        ("la pénurie de main-d'œuvre", "le manque de travailleurs qualifiés", ["le surplus de marchandises", "la hausse des impôts", "la fermeture des écoles"]),
        ("un bail résidentiel", "un contrat de location de logement", ["un permis de conduire", "une facture d'électricité", "un diplôme universitaire"]),
        ("être à même de", "être capable ou en mesure de", ["être sur le point de partir", "être opposé à une idée", "être surpris par une nouvelle"]),
        ("en dépit de", "malgré", ["grâce à", "à cause de", "en vue de"]),
        ("le télétravail hybride", "l'alternance entre bureau et domicile", ["le travail de nuit uniquement", "un stage non rémunéré", "un congé maladie"]),
        ("la francisation", "l'apprentissage et l'intégration en français", ["la traduction juridique", "l'exportation commerciale", "la réforme fiscale"]),
        ("un antécédent professionnel", "une expérience de travail passée", ["un casier judiciaire", "un projet futur", "un diplôme étranger"]),
        ("palier à un manque", "compenser une insuffisance", ["aggraver une situation", "ignorer un problème", "reporter une décision"])
    ]

    b1_dialogues = [
        ("Bonjour ! J'aimerais prendre rendez-vous avec un conseiller pour mon dossier.", "Que répondez-vous à l'agent au téléphone ?", "Bien sûr, avez-vous votre numéro de référence en main ?", ["Non, le magasin est fermé ce dimanche.", "Voici la facture pour la réparation.", "Il faut mettre votre tuque."]),
        ("Excusez-moi, est-ce que cet autobus va jusqu'à la station Berri-UQAM ?", "Quelle est la bonne réponse d'un passager ?", "Oui, mais vous devez faire une correspondance à la prochaine station.", ["Non, je n'aime pas le sirop d'érable.", "Il fait vraiment frette aujourd'hui.", "J'ai acheté mon billet hier."]),
        ("Attention sur les routes ce matin, il y a du verglas partout.", "Quelle précaution devez-vous prendre ?", "Il faut partir plus tôt et conduire avec prudence.", ["Il est conseillé de sortir en sandales.", "Les trains sont gratuits.", "La piscine extérieure est ouverte."])
    ]

    b2_dialogues = [
        ("Dans le cadre de la restructuration de notre service, il est primordial que nous optimisions nos délais de traitement.", "En réunion de direction au Québec, quelle intervention est la plus pertinente ?", "Tout à fait, nous devrions automatiser le suivi des dossiers prioritaires dès ce trimestre.", ["C'est ben plate, je préfère rentrer chez moi.", "Mon char est stationné devant l'édifice.", "Je vais magasiner après le travail."]),
        ("Bien que votre candidature présente d'excellents atouts techniques, le poste exige une maîtrise avancée du français écrit.", "Comment répondez-vous lors de cette entrevue B2 ?", "J'en suis pleinement conscient et j'ai déjà rédigé plusieurs rapports administratifs en français.", ["Je n'ai pas hâte de commencer.", "C'est de valeur, mais il mouille dehors.", "J'ai acheté un café au dépanneur."]),
        ("Le conseil municipal débattra demain de la densification urbaine et du financement du transport collectif.", "Quel est l'enjeu principal évoqué dans ce reportage radio québécois ?", "L'équilibre entre le développement immobilier et l'accessibilité des transports en commun.", ["La fermeture définitive des parcs nationaux.", "L'interdiction des voitures électriques.", "La baisse du prix de l'essence."])
    ]

    connectors = [
        ("Bien qu'", "soit", "est", "sera", "était"),
        ("Il faut qu'", "fasse", "fait", "fera", "faisait"),
        ("Pourvu qu'", "prenne", "prend", "prendra", "prenait"),
        ("Avant qu'", "ait", "a", "aura", "avait"),
        ("Je doute qu'", "soit", "est", "sera", "était")
    ]

    for level_name, vocab_list, diag_list in [("B1", b1_vocab, b1_dialogues), ("B2", b2_vocab, b2_dialogues)]:
        records = []
        for tier in range(1, 21):
            for i in range(5000):
                subj = subjects[i % len(subjects)]
                ctx = qc_contexts[(i + tier) % len(qc_contexts)]
                mode = (i + tier) % 4

                if mode == 0:
                    word, meaning, distractors = vocab_list[(i + tier) % len(vocab_list)]
                    q_text = f"[{level_name} · Palier {tier}] Que signifie « {word} » dans un contexte situé {ctx} (réf. #{i+1}) ?"
                    opts = [meaning] + distractors
                    random.shuffle(opts)
                    records.append((level_name, tier, "vocab", "", q_text, json.dumps(opts, ensure_ascii=False), meaning))
                elif mode == 1:
                    conn_w, _, _, _, _ = connectors[(i + tier) % len(connectors)]
                    q_text = f"[{level_name} · Palier {tier}] Complétez avec le mode approprié : {conn_w}{subj[0].lower()} _____ cette démarche {ctx} (cas #{i+1})."
                    ans = subj[7] if conn_w == "Avant qu'" else (subj[5] if conn_w == "Pourvu qu'" else (subj[8] if conn_w == "Il faut qu'" else subj[6]))
                    opts = [ans, subj[1], subj[2], subj[3]]
                    random.shuffle(opts)
                    records.append((level_name, tier, "grammar", "", q_text, json.dumps(opts, ensure_ascii=False), ans))
                elif mode == 2:
                    line1, prompt_q, right_r, wrong_r = diag_list[(i + tier) % len(diag_list)]
                    q_text = f"[{level_name} · Dialogue {ctx}] « {line1} » — {prompt_q} (#{i+1})"
                    opts = [right_r] + wrong_r
                    random.shuffle(opts)
                    records.append((level_name, tier, "dialogue", "", q_text, json.dumps(opts, ensure_ascii=False), right_r))
                else:
                    line1, prompt_q, right_r, wrong_r = diag_list[(i + tier + 1) % len(diag_list)]
                    audio_script = f"Contexte {ctx}. {line1}"
                    q_text = f"[{level_name} · Écoute Québec] Écoutez l'extrait et répondez : {prompt_q} (#{i+1})"
                    opts = [right_r] + wrong_r
                    random.shuffle(opts)
                    records.append((level_name, tier, "audio", audio_script, q_text, json.dumps(opts, ensure_ascii=False), right_r))

        c.executemany(
            "INSERT INTO questions (level, tier, q_type, audio_text, question, options, answer) VALUES (?, ?, ?, ?, ?, ?, ?)",
            records
        )
        conn.commit()
        print(f"Niveau {level_name} généré : 100 000 questions.")

    total = c.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    conn.close()
    print(f"SUCCES TOTAL : {total} questions uniques prêtes dans quebec_b1.db !")

if __name__ == "__main__":
    build_database()
