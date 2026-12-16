import sqlite3
import json
import random
from datetime import datetime
from zoneinfo import ZoneInfo

def build_database():
    conn = sqlite3.connect("quebec_b1.db")
    c = conn.cursor()
    c.execute("PRAGMA synchronous = OFF")
    c.execute("PRAGMA journal_mode = MEMORY")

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
            answer TEXT,
            explanation TEXT
        )
    """)

    today_qc = datetime.now(ZoneInfo("America/Toronto")).strftime("%Y-%m-%d")

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS users (
            email TEXT PRIMARY KEY,
            full_name TEXT,
            password_hash TEXT,
            placement_done INTEGER DEFAULT 0,
            access_blocked INTEGER DEFAULT 0,
            b1_lesson INTEGER DEFAULT 1,
            b2_unlocked INTEGER DEFAULT 0,
            b2_lesson INTEGER DEFAULT 1,
            final_unlocked INTEGER DEFAULT 0,
            syrup_liters REAL DEFAULT 0.0,
            total_earned REAL DEFAULT 0.0,
            maple_leaves INTEGER DEFAULT 5,
            last_leaf_date TEXT DEFAULT '{today_qc}'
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
        ("un char", "une voiture", ["un vélo", "un autobus", "un train"], "Au Québec, « un char » est le terme courant pour désigner une automobile."),
        ("une tuque", "un bonnet d'hiver", ["des gants", "un manteau", "une écharpe"], "« Une tuque » désigne un bonnet en laine porté durant l'hiver québécois."),
        ("il mouille", "il pleut", ["il neige", "il fait soleil", "il vente"], "Le verbe « mouiller » utilisé impersonnellement signifie qu'il pleut."),
        ("il fait frette", "il fait très froid", ["il fait chaud", "il fait doux", "il y a du brouillard"], "« Frette » est un québécisme qui exprime un froid intense et glacial."),
        ("magasiner", "faire du shopping", ["lire un journal", "cuisiner", "nettoyer"], "« Magasiner » est l'équivalent québécois standard de « faire les boutiques / du shopping »."),
        ("un dépanneur", "une petite épicerie de quartier", ["un garagiste", "un ordinateur", "un policier"], "Un « dépanneur » est un commerce de proximité ouvert tard pour les achats essentiels."),
        ("jaser", "bavarder amicalement", ["crier", "chanter", "mentir"], "« Jaser » signifie discuter de manière détendue et amicale."),
        ("être tanné", "en avoir assez", ["être bronzé", "être ravi", "être surpris"], "« Être tanné » exprime la lassitude ou l'agacement face à une situation."),
        ("c'est plate", "c'est ennuyeux ou dommage", ["c'est drôle", "c'est délicieux", "c'est cher"], "Prononcé avec un « a » long, « plate » signifie ennuyeux ou décevant."),
        ("avoir hâte", "attendre avec impatience", ["être en retard", "avoir peur", "être fatigué"], "« Avoir hâte de/à » exprime l'impatience positive avant un événement.")
    ]

    b2_vocab = [
        ("faire un suivi", "vérifier l'avancement d'un dossier", ["quitter son emploi", "changer de ville", "suivre quelqu'un"], "En milieu professionnel québécois, « faire un suivi » désigne le contrôle de l'évolution d'une demande."),
        ("mettre l'épaule à la roue", "contribuer activement à un effort collectif", ["réparer un véhicule", "abandonner un projet", "prendre congé"], "Cette expression idiomatique signifie s'engager concrètement pour faire avancer un projet commun."),
        ("la pénurie de main-d'œuvre", "le manque de travailleurs qualifiés", ["le surplus de marchandises", "la hausse des impôts", "la fermeture des écoles"], "Terme économique désignant l'insuffisance de candidats disponibles sur le marché du travail."),
        ("un bail résidentiel", "un contrat de location de logement", ["un permis de conduire", "une facture d'électricité", "un diplôme universitaire"], "Au Québec, le « bail » est le contrat officiel encadré par le Tribunal administratif du logement (TAL)."),
        ("être à même de", "être capable ou en mesure de", ["être sur le point de partir", "être opposé à une idée", "être surpris par une nouvelle"], "Locution soutenue de niveau B2 signifiant « avoir la capacité ou les compétences pour »."),
        ("en dépit de", "malgré", ["grâce à", "à cause de", "en vue de"], "Préposition formelle exprimant la concession, synonyme de « malgré »."),
        ("le télétravail hybride", "l'alternance entre bureau et domicile", ["le travail de nuit uniquement", "un stage non rémunéré", "un congé maladie"], "Organisation du travail combinant présence au bureau et travail à distance."),
        ("la francisation", "l'apprentissage et l'intégration en français", ["la traduction juridique", "l'exportation commerciale", "la réforme fiscale"], "Programme officiel du gouvernement du Québec destiné aux nouveaux arrivants."),
        ("un antécédent professionnel", "une expérience de travail passée", ["un casier judiciaire", "un projet futur", "un diplôme étranger"], "Désigne l'historique des emplois et responsabilités exercés par un candidat."),
        ("pallier un manque", "compenser une insuffisance", ["aggraver une situation", "ignorer un problème", "reporter une décision"], "Verbe transitif direct (sans « à ») signifiant remédier à une lacune.")
    ]

    connectors = [
        ("Bien qu'", "soit", "est", "sera", "était", "La locution conjonctive « bien que » exprime la concession et exige toujours le mode subjonctif."),
        ("Il faut qu'", "fasse", "fait", "fera", "faisait", "La tournure impersonnelle « il faut que » exprime l'obligation et régit le subjonctif."),
        ("Pourvu qu'", "prenne", "prend", "prendra", "prenait", "« Pourvu que » introduit une condition indispensable et se construit avec le subjonctif."),
        ("Avant qu'", "ait", "a", "aura", "avait", "« Avant que » exprime l'antériorité et demande obligatoirement le subjonctif."),
        ("Je doute qu'", "soit", "est", "sera", "était", "Le verbe « douter que » exprime l'incertitude, ce qui déclenche l'emploi du subjonctif.")
    ]
    placement_records = []
    a2_templates = [
        ("Hier, {s} _____ au dépanneur {c}.", 1, " fait", "L'indicateur « Hier » demande le passé composé avec l'auxiliaire avoir."),
        ("Demain, {s} _____ prendre l'autobus {c}.", 4, "", "Le futur proche se forme avec le verbe « aller » au présent + infinitif."),
        ("En ce moment, {s} _____ une démarche importante {c}.", 3, "", "Le présent de l'indicatif exprime une action qui se déroule maintenant."),
        ("Chaque hiver {c}, il faut porter _____ pour protéger sa tête.", None, "une tuque", "Au Québec, « une tuque » est le mot courant pour un bonnet d'hiver."),
        ("Quand quelqu'un dit « il mouille » {c}, cela signifie :", None, "il pleut", "Au Québec, « il mouille » est l'expression usuelle pour dire qu'il pleut."),
        ("Pour acheter du lait ou du pain tard le soir {c}, on va :", None, "au dépanneur", "Un « dépanneur » est une petite épicerie de quartier ouverte tard."),
        ("Si votre ami québécois dit « j'ai hâte de te voir », il veut dire :", None, "j'attends ce moment avec impatience", "« Avoir hâte » exprime une impatience positive."),
        ("Dans un restaurant {c}, « magasiner » signifie :", None, "faire du shopping", "Au Québec, « magasiner » veut dire faire les boutiques.")
    ]
    for i in range(750):
        subj = subjects[i % len(subjects)]
        ctx = qc_contexts[i % len(qc_contexts)]
        tpl, v_idx, suffix, exp = a2_templates[i % len(a2_templates)]
        q_txt = tpl.format(s=subj[0].lower(), c=ctx)
        if v_idx is not None:
            ans = f"{subj[v_idx]}{suffix}"
            opts = [ans, f"{subj[2]} fait", f"{subj[3]}ra", f"{subj[1]} allait"]
        else:
            ans = suffix
            distractors = ["un char", "il fait frette", "jaser", "c'est plate", "être tanné"]
            opts = [ans] + [d for d in distractors if d != ans][:3]
        random.shuffle(opts)
        placement_records.append(("PLACEMENT", 1, "a2_b1", "", q_txt, json.dumps(opts, ensure_ascii=False), ans, exp))

    for i in range(250):
        subj = subjects[i % len(subjects)]
        ctx = qc_contexts[i % len(qc_contexts)]
        if i % 2 == 0:
            w, mean, dist, exp = b2_vocab[i % len(b2_vocab)]
            q_txt = f"[Niveau B1/B2] Dans un contexte professionnel {ctx}, que signifie « {w} » ?"
            opts = [mean] + dist
            random.shuffle(opts)
            placement_records.append(("PLACEMENT", 2, "b1_b2", "", q_txt, json.dumps(opts, ensure_ascii=False), mean, exp))
        else:
            conn_w, _, _, _, _, exp = connectors[i % len(connectors)]
            q_txt = f"[Niveau B1/B2] Choisissez le mode verbal correct : {conn_w}{subj[0].lower()} _____ ce dossier {ctx}."
            ans = subj[7] if conn_w == "Avant qu'" else (subj[5] if conn_w == "Pourvu qu'" else (subj[8] if conn_w == "Il faut qu'" else subj[6]))
            opts = [ans, subj[1], subj[2], subj[3]]
            random.shuffle(opts)
            placement_records.append(("PLACEMENT", 2, "b1_b2", "", q_txt, json.dumps(opts, ensure_ascii=False), ans, f"{exp} Avec « {subj[0]} », on emploie « {ans} »."))

    c.executemany("INSERT INTO questions (level, tier, q_type, audio_text, question, options, answer, explanation) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", placement_records)


    b1_diag = [
        ("Bonjour ! J'aimerais prendre rendez-vous avec un conseiller.", "Que répondez-vous au téléphone ?", "Bien sûr, avez-vous votre numéro de référence ?", ["Le magasin est fermé.", "Voici la facture du char.", "Mettez votre tuque."], "Dans un accueil téléphonique formel, on demande d'abord le numéro de dossier pour identifier le demandeur."),
        ("Excusez-moi, cet autobus va-t-il à Berri-UQAM ?", "Quelle est la bonne réponse ?", "Oui, avec une correspondance à la prochaine station.", ["Il fait frette aujourd'hui.", "J'ai acheté du sirop.", "Le dépanneur est ouvert."], "Berri-UQAM est la station centrale du métro de Montréal ; une correspondance (transfert) est souvent nécessaire.")
    ]
    b2_diag = [
                ("Il est primordial que nous optimisions nos délais de traitement.", "En réunion au Québec, que proposez-vous ?", "Nous devrions automatiser le suivi des dossiers dès ce trimestre.", ["C'est ben plate.", "Mon char est dehors.", "Je vais magasiner."], "Le registre professionnel (B2) exige une proposition structurée utilisant le conditionnel de suggestion (« nous devrions »)."),
        ("Le poste exige une maîtrise avancée du français écrit.", "Comment répondez-vous en entrevue B2 ?", "J'ai déjà rédigé plusieurs rapports administratifs en français.", ["C'est de valeur.", "Il mouille beaucoup.", "J'ai acheté un café."], "En entrevue d'embauche, il faut justifier sa compétence par une expérience concrète et pertinente.")
    ]

    for level_name, vocab_list, diag_list in [("B1", b1_vocab, b1_diag), ("B2", b2_vocab, b2_diag)]:
        records = []
        for tier in range(1, 21):
            for i in range(5000):
                subj = subjects[i % len(subjects)]
                ctx = qc_contexts[(i + tier) % len(qc_contexts)]
                mode = (i + tier) % 4
                if mode == 0:
                    w, mean, dist, exp = vocab_list[(i + tier) % len(vocab_list)]
                    q_txt = f"[{level_name} · Palier {tier}] Que signifie « {w} » {ctx} (#{i+1}) ?"
                    opts = [mean] + dist
                    random.shuffle(opts)
                    records.append((level_name, tier, "vocab", "", q_txt, json.dumps(opts, ensure_ascii=False), mean, exp))
                elif mode == 1:
                    conn_w, _, _, _, _, exp = connectors[(i + tier) % len(connectors)]
                    q_txt = f"[{level_name} · Palier {tier}] Complétez : {conn_w}{subj[0].lower()} _____ cette démarche {ctx} (#{i+1})."
                    ans = subj[7] if conn_w == "Avant qu'" else (subj[5] if conn_w == "Pourvu qu'" else (subj[8] if conn_w == "Il faut qu'" else subj[6]))
                    opts = [ans, subj[1], subj[2], subj[3]]
                    random.shuffle(opts)
                    records.append((level_name, tier, "grammar", "", q_txt, json.dumps(opts, ensure_ascii=False), ans, f"{exp} Avec « {subj[0]} », on utilise « {ans} »."))
                elif mode == 2:
                    l1, pq, rr, wr, exp = diag_list[(i + tier) % len(diag_list)]
                    q_txt = f"[{level_name} · Dialogue {ctx}] « {l1} » — {pq} (#{i+1})"
                    opts = [rr] + wr
                    random.shuffle(opts)
                    records.append((level_name, tier, "dialogue", "", q_txt, json.dumps(opts, ensure_ascii=False), rr, exp))
                else:
                    l1, pq, rr, wr, exp = diag_list[(i + tier + 1) % len(diag_list)]
                    q_txt = f"[{level_name} · Écoute Québec] Écoutez et répondez : {pq} (#{i+1})"
                    opts = [rr] + wr
                    random.shuffle(opts)
                    records.append((level_name, tier, "audio", f"Contexte {ctx}. {l1}", q_txt, json.dumps(opts, ensure_ascii=False), rr, exp))
        c.executemany("INSERT INTO questions (level, tier, q_type, audio_text, question, options, answer, explanation) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", records)
        conn.commit()
    conn.close()

if __name__ == "__main__":
    build_database()

