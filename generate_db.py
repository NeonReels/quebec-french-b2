import sqlite3
import random

DB_NAME = "quebec_french.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute("DROP TABLE IF EXISTS questions")
    
    c.execute("""
        CREATE TABLE questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT NOT NULL,          -- 'PLACEMENT_A2', 'PLACEMENT_B1', 'B1', 'B2'
            topic TEXT NOT NULL,          -- თემა ადაპტური სწავლებისთვის
            template_id TEXT NOT NULL,    -- შაბლონის ID დუბლირების ასაცილებლად
            question TEXT NOT NULL,
            options TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation TEXT NOT NULL,
            audio_text TEXT
        )
    """)
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            current_level TEXT DEFAULT 'PLACEMENT',
            b1_lesson INTEGER DEFAULT 1,
            b2_lesson INTEGER DEFAULT 1,
            b1_exam_passed INTEGER DEFAULT 0,
            syrup_liters REAL DEFAULT 1.0,
            leaves_left INTEGER DEFAULT 5,
            last_leaf_reset TEXT
        )
    """)
    
    c.execute("""
        CREATE TABLE IF NOT EXISTS user_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            question_id INTEGER NOT NULL,
            topic TEXT NOT NULL,
            correct_count INTEGER DEFAULT 0,
            wrong_count INTEGER DEFAULT 0,
            last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(username, question_id)
        )
    """)
    
    conn.commit()
    return conn

def make_q(level, topic, tpl_id, q_text, correct, distractors, explanation, audio=""):
    opts = [correct] + distractors
    random.shuffle(opts)
    return (level, topic, tpl_id, q_text, "||".join(opts), correct, explanation, audio)

def generate_placement_a2():
    """აგენერირებს 800 უნიკალურ A2->B1 კლასიკური ფრანგული გრამატიკისა და ლექსიკის კითხვას."""
    questions = []
    
    subjects = [
        ("Je", 0), ("Tu", 1), ("Il", 2), ("Elle", 2), ("On", 2),
        ("Nous", 3), ("Vous", 4), ("Ils", 5), ("Elles", 5)
    ]
    
    verbs_present = [
        ("aller", "au bureau chaque matin", ["vais", "vas", "va", "allons", "allez", "vont"], "Le verbe « aller » est irrégulier au présent."),
        ("faire", "du sport le week-end", ["fais", "fais", "fait", "faisons", "faites", "font"], "Attention à « vous faites » et « ils font »."),
        ("prendre", "le métro pour rentrer", ["prends", "prends", "prend", "prenons", "prenez", "prennent"], "Le verbe « prendre » double le 'n' à la 3e personne du pluriel."),
        ("pouvoir", "terminer ce travail aujourd'hui", ["peux", "peux", "peut", "pouvons", "pouvez", "peuvent"], "« Pouvoir » prend un 'x' avec je/tu au présent."),
        ("vouloir", "apprendre le français rapidement", ["veux", "veux", "veut", "voulons", "voulez", "veulent"], "« Vouloir » se conjugue : je veux, tu veux, il veut..."),
        ("devoir", "envoyer ce document avant midi", ["dois", "dois", "doit", "devons", "devez", "doivent"], "« Devoir » exprime l'obligation : je dois, nous devons..."),
        ("venir", "de Montréal pour la réunion", ["viens", "viens", "vient", "venons", "venez", "viennent"], "« Venir » change de radical : je viens / nous venons."),
        ("voir", "souvent mes collègues au café", ["vois", "vois", "voit", "voyons", "voyez", "voient"], "Avec « nous » et « vous », le 'i' devient 'y' : voyons, voyez."),
        ("savoir", "parler deux langues couramment", ["sais", "sais", "sait", "savons", "savez", "savent"], "« Savoir » au singulier : je sais, tu sais, il sait."),
        ("dire", "toujours la vérité à mes amis", ["dis", "dis", "dit", "disons", "dites", "disent"], "Attention à la forme irrégulière « vous dites »."),
        ("mettre", "un manteau chaud en hiver", ["mets", "mets", "met", "mettons", "mettez", "mettent"], "« Mettre » s'écrit avec un seul 't' au singulier et deux au pluriel."),
        ("partir", "en vacances demain matin", ["pars", "pars", "part", "partons", "partez", "partent"], "« Partir » perd son 't' au singulier : je pars, tu pars, il part."),
        ("sortir", "avec des amis ce soir", ["sors", "sors", "sort", "sortons", "sortez", "sortent"], "Comme « partir », « sortir » fait : je sors, nous sortons."),
        ("dormir", "au moins huit heures par nuit", ["dors", "dors", "dort", "dormons", "dormez", "dorment"], "« Dormir » perd le 'm' au singulier : je dors, il dort."),
        ("lire", "le journal tous les matins", ["lis", "lis", "lit", "lisons", "lisez", "lisent"], "« Lire » au présent : je lis, nous lisons, ils lisent."),
        ("écrire", "un courriel important au directeur", ["écris", "écris", "écrit", "écrivons", "écrivez", "écrivent"], "Le 'v' apparaît au pluriel : nous écrivons, ils écrivent."),
        ("boire", "un grand verre d'eau fraîche", ["bois", "bois", "boit", "buvons", "buvez", "boivent"], "Radical irrégulier avec nous/vous : nous buvons, vous buvez."),
        ("connaître", "très bien ce quartier de la ville", ["connais", "connais", "connaît", "connaissons", "connaissez", "connaissent"], "N'oubliez pas l'accent circonflexe sur le 'î' devant 't' : il connaît."),
        ("attendre", "le bus devant la station", ["attends", "attends", "attend", "attendons", "attendez", "attendent"], "Les verbes en -dre gardent le 'd' à la 3e personne du singulier : il attend."),
        ("choisir", "un bon restaurant pour dîner", ["choisis", "choisis", "choisit", "choisissons", "choisissez", "choisissent"], "Verbe du 2e groupe en -ir : -is, -is, -it, -issons, -issez, -issent.")
    ]
    
    for v_idx, (inf, comp, forms, exp) in enumerate(verbs_present):
        for s_idx, (subj, f_idx) in enumerate(subjects):
            correct = forms[f_idx]
            pool = list(set([f for f in forms if f != correct] + [inf]))
            distractors = random.sample(pool, 3)
            q_text = f"Complétez au présent ({inf}) : « {subj} _____ {comp}. »"
            questions.append(make_q("PLACEMENT_A2", "verbes_present", f"pres_{v_idx}_{s_idx}", q_text, correct, distractors, exp))

    pc_items = [
        ("Hier, j'_____ un film très intéressant.", "ai regardé", ["suis regardé", "ai regarder", "regardais"], "Avec l'auxiliaire « avoir », le participe passé des verbes en -er se termine par -é."),
        ("La semaine dernière, Marie _____ à Québec.", "est allée", ["a allé", "est allé", "a allée"], "« Aller » se conjugue avec « être » et s'accorde avec le sujet féminin (Marie -> allée)."),
        ("Nous _____ nos billets d'avion hier soir.", "avons acheté", ["sommes achetés", "avons acheter", "achetions"], "« Acheter » utilise l'auxiliaire « avoir »."),
        ("Ils _____ très tard de la fête.", "sont rentrés", ["ont rentré", "sont rentré", "ont rentrés"], "« Rentrer » utilise « être » et s'accorde au masculin pluriel (-és)."),
        ("Tu _____ ton passeport avant de partir ?", "as pris", ["es pris", "as prendu", "as prendre"], "Le participe passé de « prendre » est « pris » (avec avoir)."),
        ("Elle _____ à 7 heures ce matin.", "s'est réveillée", ["s'a réveillée", "est réveillé", "se réveillée"], "Tous les verbes pronominaux se conjuguent avec « être » au passé composé."),
        ("Vous _____ le nouveau musée d'art ?", "avez visité", ["êtes visités", "avez visiter", "visitiez"], "« Visiter » se conjugue avec « avoir »."),
        ("Mes parents _____ en France l'été dernier.", "sont partis", ["ont parti", "sont parti", "ont partis"], "« Partir » est un verbe de mouvement qui utilise « être » (+ accord -s)."),
        ("J'_____ beaucoup de café ce matin.", "ai bu", ["suis bu", "ai boire", "ai buvé"], "Le participe passé de « boire » est « bu »."),
        ("Elles _____ devant la gare pendant une heure.", "ont attendu", ["sont attendues", "ont attendues", "ont attendre"], "« Attendre » se conjugue avec « avoir » (pas d'accord avec le sujet)."),
        ("Le train _____ à l'heure exacte.", "est arrivé", ["a arrivé", "est arrivée", "arrivait"], "« Arriver » se conjugue avec « être »."),
        ("On _____ une excellente soirée ensemble.", "a passé", ["est passé", "a passer", "avons passé"], "« Passer » suivi d'un COD (une soirée) utilise « avoir »."),
        ("Sophie et Claire _____ ensemble au lycée.", "ont étudié", ["sont étudiées", "ont étudiées", "ont étudier"], "« Étudier » utilise « avoir » : le participe passé reste invariable avec le sujet."),
        ("Je _____ dans les escaliers hier.", "suis tombé", ["ai tombé", "suis tomber", "tombais"], "« Tomber » se conjugue toujours avec « être »."),
        ("Nous _____ de notre voyage hier après-midi.", "sommes revenus", ["avons revenu", "sommes revenu", "avons revenus"], "« Revenir » utilise l'auxiliaire « être » et prend un 's' avec « nous ».")
    ]
    
    time_markers = ["Hier,", "La semaine passée,", "L'année dernière,", "Ce matin,", "Samedi dernier,", "Il y a deux jours,", "Pendant les vacances,", "Avant-hier,"]
    for idx, (base_q, corr, dist, exp) in enumerate(pc_items):
        for t_idx, tm in enumerate(time_markers):
            q_var = base_q.replace("Hier,", tm) if "Hier," in base_q else f"{tm} {base_q[0].lower() + base_q[1:]}"
            questions.append(make_q("PLACEMENT_A2", "passe_compose", f"pc_{idx}_{t_idx}", q_var, corr, dist, exp))

    geo_items = [
        ("J'habite _____ Canada depuis trois ans.", "au", ["en", "à", "dans"], "Les pays masculins singuliers commençant par une consonne prennent « au » (le Canada -> au Canada)."),
        ("Nous partons en vacances _____ France.", "en", ["au", "à", "aux"], "Les pays féminins (terminés par -e) prennent « en » (la France -> en France)."),
        ("Mon frère travaille _____ États-Unis.", "aux", ["au", "en", "à"], "Les pays pluriels prennent « aux » (les États-Unis -> aux États-Unis)."),
def generate_placement_b1():
    """აგენერირებს 300 უნიკალურ B1->B2 შესასვლელი ტესტის კითხვას."""
    questions = []
    
    subj_items = [
        ("Il faut que tu _____ tes devoirs avant de sortir.", "fasses", ["fais", "fera", "faisais"], "Après « il faut que », on utilise toujours le subjonctif présent (faire -> que tu fasses)."),
        ("Je veux que vous _____ à l'heure demain matin.", "soyez", ["êtes", "serez", "étiez"], "Le verbe « vouloir que » exige le subjonctif (être -> que vous soyez)."),
        ("Bien qu'il _____ froid, nous allons marcher au parc.", "fasse", ["fait", "fera", "faisait"], "La conjonction « bien que » est toujours suivie du subjonctif."),
        ("Je doute qu'ils _____ venir à la réunion ce soir.", "puissent", ["peuvent", "pourront", "pouvaient"], "Le doute (« douter que ») entraîne l'emploi du subjonctif (pouvoir -> puissent)."),
        ("Il est important que nous _____ une décision rapidement.", "prenions", ["prenons", "prendrons", "preniez"], "« Il est important que » exprime la nécessité -> subjonctif (prendre -> que nous prenions)."),
        ("Je pense que ce projet _____ très intéressant.", "est", ["soit", "était", "sera"], "À la forme affirmative, « penser que » exprime une certitude -> indicatif (est)."),
        ("Je ne pense pas qu'il _____ raison sur ce point.", "ait", ["a", "aura", "avait"], "À la forme négative, « ne pas penser que » exprime l'incertitude -> subjonctif (avoir -> ait)."),
        ("Avant qu'elle ne _____, donne-lui ce dossier.", "parte", ["part", "partira", "partait"], "« Avant que » est toujours suivi du subjonctif (partir -> qu'elle parte)."),
        ("Je suis content que tu _____ obtenu ce poste à Québec.", "aies", ["as", "auras", "avais"], "Les verbes de sentiment (« être content que ») demandent le subjonctif."),
        ("Il vaut mieux que vous _____ le train plutôt que la voiture.", "preniez", ["prenez", "prendrez", "preniez"], "« Il vaut mieux que » exprime un conseil fort -> subjonctif.")
    ]
    
    contexts = [
        "En réunion professionnelle :", "Dans une conversation quotidienne :", "Lors d'un entretien :",
        "Dans un courriel formel :", "À l'université :", "Entre collègues :",
        "Dans un débat :", "Au téléphone :", "À la maison :", "En voyage :"
    ]
    
    for idx, (sent, corr, dist, exp) in enumerate(subj_items):
        for c_idx, ctx in enumerate(contexts):
            questions.append(make_q("PLACEMENT_B1", "subjonctif_b1", f"pl_subj_{idx}_{c_idx}", f"{ctx} « {sent} »", corr, dist, exp))

    cond_items = [
        ("Si j'avais plus de temps, je _____ le français tous les jours.", "pratiquerais", ["pratiquerai", "pratiquais", "pratique"], "Hypothèse irréelle dans le présent : Si + imparfait -> conditionnel présent."),
        ("Si nous habitions à Montréal, nous _____ souvent au festival de jazz.", "irions", ["irons", "allions", "allons"], "« Aller » au conditionnel présent avec « nous » : nous irions."),
        ("À ta place, je _____ immédiatement cette offre d'emploi.", "accepterais", ["accepterai", "acceptais", "accepte"], "Le conseil (« à ta place ») s'exprime au conditionnel présent."),
        ("_____ -vous me dire où se trouve la gare centrale, s'il vous plaît ?", "Pourriez", ["Pouvez", "Pourrez", "Pouviez"], "Pour demander poliment, on utilise « pourriez-vous » (conditionnel de politesse)."),
        ("Si tu étudiais davantage, tu _____ facilement ton examen B2.", "réussirais", ["réussiras", "réussissais", "réussis"], "Structure : Si + imparfait -> conditionnel présent."),
        ("S'il faisait beau demain, on _____ une randonnée en forêt.", "ferait", ["fera", "faisait", "fait"], "« Faire » au conditionnel présent : on ferait."),
        ("J'_____ beaucoup visiter la Gaspésie cet été.", "aimerais", ["aimerai", "aimais", "aime"], "Le souhait s'exprime avec « j'aimerais » (conditionnel présent)."),
        ("Si vous aviez une voiture, vous _____ voyager plus librement.", "pourriez", ["pourrez", "pouviez", "pouvez"], "« Pouvoir » au conditionnel présent : vous pourriez."),
        ("S'ils connaissaient la vérité, ils _____ très surpris.", "seraient", ["seront", "étaient", "sont"], "« Être » au conditionnel présent : ils seraient."),
        ("Il _____ préférable de réserver nos billets à l'avance.", "serait", ["sera", "était", "est"], "Suggestion polie au conditionnel : « il serait préférable ».")
    ]
    
    for idx, (sent, corr, dist, exp) in enumerate(cond_items):
        for c_idx, ctx in enumerate(contexts):
            questions.append(make_q("PLACEMENT_B1", "conditionnel_b1", f"pl_cond_{idx}_{c_idx}", f"{ctx} « {sent} »", corr, dist, exp))

    conn_items = [
        ("C'est le livre _____ je t'ai parlé la semaine dernière.", "dont", ["que", "qui", "où"], "On dit « parler de quelque chose » -> le pronom relatif est « dont »."),
        ("Il est venu travailler _____ sa forte fièvre.", "malgré", ["bien que", "pourtant", "car"], "« Malgré » est suivi d'un nom (sa forte fièvre), alors que « bien que » est suivi d'un verbe."),
        ("Nous avons pris un taxi _____ arriver à l'heure à l'aéroport.", "afin d'", ["pour que", "parce qu'", "donc"], "« Afin de » + infinitif exprime le but lorsque le sujet est le même."),
        ("Il pleuvait très fort ; _____, le match a été maintenu.", "pourtant", ["puisque", "donc", "afin que"], "« Pourtant » exprime une opposition / concession entre deux faits."),
        ("La personne à _____ j'ai envoyé le dossier est absente.", "qui", ["que", "dont", "laquelle"], "Après une préposition (à), pour une personne, on utilise « qui »."),
        ("Voici l'entreprise pour _____ je travaille depuis deux ans.", "laquelle", ["qui", "dont", "où"], "Après une préposition (pour), pour une chose féminine (entreprise), on utilise « laquelle »."),
        ("_____ il soit très fatigué, il continue à réviser ses cours.", "Quoiqu'", ["Parce qu'", "Puisqu'", "Alors qu'"], "« Quoique » (= bien que) exprime la concession et demande le subjonctif."),
        ("Tu n'as pas dormi cette nuit, _____ tu as l'air épuisé.", "c'est pourquoi", ["cependant", "bien que", "malgré"], "« C'est pourquoi » introduit une conséquence logique."),
        ("J'ai acheté tous les ingrédients _____ préparer un bon repas.", "pour", ["pour que", "car", "donc"], "« Pour » + infinitif exprime le but."),
        ("Le quartier _____ nous avons emménagé est très dynamique.", "où", ["dont", "que", "lequel"], "« Où » remplace un complément de lieu.")
    ]
    
    for idx, (sent, corr, dist, exp) in enumerate(conn_items):
        for c_idx, ctx in enumerate(contexts):
            questions.append(make_q("PLACEMENT_B1", "connecteurs_b1", f"pl_conn_{idx}_{c_idx}", f"{ctx} « {sent} »", corr, dist, exp))

    random.shuffle(questions)
    return questions[:300]

def generate_b1_course():
    """აგენერირებს 30,000 უნიკალურ B1 კურსის კითხვას."""
    questions = []
    
    scenarios = [
        "À la banque :", "Au travail :", "Chez le médecin :",
        "À la mairie :", "Dans un magasin :", "À l'université :",
        "Au téléphone :", "Dans le train :", "À l'aéroport :",
        "Au restaurant :", "Dans un logement :", "À la poste :",
        "Au gymnase :", "À l'agence de voyage :", "Dans une librairie :"
    ]
    
    b1_grammar_templates = [
        ("b1_temps_recit", "Quand je _____ jeune, je _____ souvent au hockey l'hiver.", "étais / jouais", ["ai été / ai joué", "étais / ai joué", "ai été / jouais"], "Description et habitude dans le passé : les deux verbes se mettent à l'imparfait."),
        ("b1_temps_recit", "Je _____ tranquillement quand le téléphone _____.", "lisais / a sonné", ["ai lu / sonnait", "lisais / sonnait", "ai lu / a sonné"], "Action en cours (imparfait : lisais) interrompue par un événement soudain (passé composé : a sonné)."),
        ("b1_temps_recit", "Hier, il _____ très froid, alors nous _____ à la maison.", "faisait / sommes restés", ["a fait / restions", "faisait / restions", "a fait / sommes restés"], "Contexte météo (imparfait) + action ponctuelle (passé composé)."),
        ("b1_temps_recit", "Pendant que tu _____ le dîner, j'_____ la table.", "préparais / ai mis", ["as préparé / mettais", "préparais / mettais", "as préparé / ai mis"], "Action durable en arrière-plan (imparfait) et action accomplie (passé composé)."),
        ("b1_temps_recit", "Autrefois, les gens _____ beaucoup plus de lettres papier.", "écrivaient", ["ont écrit", "écriront", "écrivent"], "« Autrefois » indique une habitude révolue dans le passé -> imparfait."),
        ("b1_plus_que_parfait", "Quand je suis arrivé à la gare, le train _____ déjà _____.", "était / parti", ["a / parti", "est / parti", "avait / parti"], "Antériorité dans le passé : plus-que-parfait avec « être » (était parti)."),
        ("b1_plus_que_parfait", "Elle a réussi l'examen parce qu'elle _____ beaucoup _____.", "avait / étudié", ["a / étudié", "était / étudiée", "avait / étudier"], "Cause antérieure à une action passée -> plus-que-parfait (avait étudié)."),
        ("b1_plus_que_parfait", "Nous n'avons pas pu entrer car nous _____ nos clés.", "avions oublié", ["avons oublié", "étions oubliés", "oublions"], "L'oubli a eu lieu avant la tentative d'entrer -> plus-que-parfait."),
        ("b1_plus_que_parfait", "Il m'a rendu le livre que je lui _____ la semaine précédente.", "avais prêté", ["ai prêté", "prêtais", "prêterai"], "Action antérieure au passé composé -> plus-que-parfait."),
        ("b1_plus_que_parfait", "Ils étaient fatigués parce qu'ils _____ toute la nuit.", "avaient voyagé", ["ont voyagé", "voyageaient", "étaient voyagés"], "Justification d'un état passé -> plus-que-parfait."),
        ("b1_futur", "Dès que tu _____ ton diplôme, tu _____ un bon emploi.", "auras obtenu / trouveras", ["obtiendras / trouveras", "as obtenu / trouveras", "obtiens / trouvera"], "Après « dès que », on utilise le futur antérieur pour exprimer l'antériorité dans le futur."),
def generate_b2_course():
    """აგენერირებს 30,000 უნიკალურ B2 კურსის კითხვას (TEFAQ / TCF Québec B2 დონე)."""
    questions = []

    b2_scenarios = [
        "Débat télévisé à Radio-Canada :",
        "Conférence universitaire à l'UQAM :",
        "Réunion de direction à Montréal :",
        "Éditorial du journal Le Devoir :",
        "Entrevue d'embauche spécialisée :",
        "Consultation médicale spécialisée :",
        "Audience municipale à Québec :",
        "Émission culturelle :",
        "Tribune juridique :",
        "Colloque scientifique :",
        "Table ronde syndicale :",
        "Podcast sur l'immigration :"
    ]

    b2_grammar_bank = [
        ("b2_subjonctif_avance", "Je regrette sincèrement qu'il n'_____ pas _____ nous prévenir avant son départ.", "ait / pu", ["a / pu", "eût / pu", "avait / pu"], "Antériorité au subjonctif après un verbe de sentiment (« regretter que ») -> subjonctif passé (ait pu)."),
        ("b2_subjonctif_avance", "Bien que les autorités _____ plusieurs mesures, la situation demeure préoccupante.", "aient pris", ["ont pris", "avaient pris", "prendront"], "« Bien que » + action accomplie -> subjonctif passé (aient pris)."),
        ("b2_subjonctif_avance", "Il est peu probable que ce projet de loi _____ adopté avant l'automne.", "soit", ["est", "sera", "était"], "« Il est peu probable que » exprime un doute fort -> subjonctif présent (soit)."),
        ("b2_subjonctif_avance", "Nous attendrons ici jusqu'à ce que le comité _____ sa décision finale.", "rende", ["rend", "rendra", "rendait"], "« Jusqu'à ce que » exige toujours le mode subjonctif (rendre -> rende)."),
        ("b2_subjonctif_avance", "Quoi que vous _____, il faudra justifier chaque dépense auprès de la direction.", "décidiez", ["décidez", "déciderez", "décidiez-vous"], "« Quoi que » (en deux mots = quelle que soit la chose que) est toujours suivi du subjonctif."),
        ("b2_conditionnel_passe", "Si j'avais su que la route était verglacée, je _____ beaucoup plus tôt.", "serais parti", ["partirais", "suis parti", "étais parti"], "Hypothèse irréelle dans le passé : Si + plus-que-parfait -> conditionnel passé (serais parti)."),
        ("b2_conditionnel_passe", "Sans votre intervention rapide, l'entreprise _____ des pertes considérables.", "aurait subi", ["subirait", "a subi", "avait subi"], "Conséquence irréelle dans le passé -> conditionnel passé (aurait subi)."),
        ("b2_conditionnel_passe", "D'après les premières estimations, l'incident _____ causé par une panne électrique.", "aurait été", ["a été", "serait", "était"], "Le conditionnel passé journalistique exprime une information non encore confirmée."),
        ("b2_conditionnel_passe", "Vous _____ dû vérifier les clauses du contrat avant de le signer.", "auriez", ["avez", "aviez", "aurez"], "Le reproche ou le regret dans le passé s'exprime avec « auriez dû »."),
        ("b2_conditionnel_passe", "Si nous avions obtenu cette subvention, nous _____ embaucher trois chercheurs.", "aurions pu", ["pourrions", "avons pu", "avions pu"], "Si + plus-que-parfait -> conditionnel passé (aurions pu)."),
        ("b2_gerondif_participe", "C'est en _____ régulièrement des articles spécialisés que vous enrichirez votre vocabulaire.", "lisant", ["lu", "lire", "ayant lu"], "Le gérondif (« en » + participe présent) exprime le moyen ou la manière."),
        ("b2_gerondif_participe", "_____ terminé son mandat, le président a présenté son bilan annuel.", "Ayant", ["Étant", "Avoir", "En ayant"], "Le participe composé (« ayant terminé ») marque l'antériorité d'une action accomplie par le sujet."),
        ("b2_gerondif_participe", "Les candidats _____ une expérience pertinente seront convoqués en priorité.", "possédant", ["possédants", "possédé", "posséder"], "Le participe présent employé comme verbe est invariable (contrairement à l'adjectif verbal)."),
        ("b2_gerondif_participe", "Elle a quitté la salle tout en _____ son désaccord avec la proposition.", "exprimant", ["exprimée", "exprimer", "exprimé"], "« Tout en » + participe présent marque la simultanéité et parfois une nuance d'opposition."),
        ("b2_pronoms_relatifs_composes", "La réforme _____ le ministre fait allusion suscite de vifs débats.", "à laquelle", ["dont", "que", "de laquelle"], "On dit « faire allusion à quelque chose » (féminin singulier) -> « à laquelle »."),
        ("b2_pronoms_relatifs_composes", "Les critères _____ nous nous sommes basés sont tout à fait objectifs.", "sur lesquels", ["dont", "auxquels", "desquels"], "« Se baser sur des critères » (masculin pluriel) -> « sur lesquels »."),
        ("b2_pronoms_relatifs_composes", "C'est une problématique complexe à propos _____ les experts restent divisés.", "de laquelle", ["dont", "à laquelle", "où"], "Après la locution prépositive « à propos de » + nom féminin -> « de laquelle »."),
        ("b2_pronoms_relatifs_composes", "Le quartier au milieu _____ se trouve ce parc a été entièrement rénové.", "duquel", ["dont", "auquel", "lequel"], "Après « au milieu de » + nom masculin (quartier) -> « duquel »."),
        ("b2_connecteurs_b2", "Les ventes ont progressé ce trimestre, _____ un contexte économique morose.", "nonobstant", ["grâce à", "faute de", "en vue de"], "« Nonobstant » est un connecteur soutenu signifiant « malgré / en dépit de »."),
        ("b2_connecteurs_b2", "Il convient d'agir dès maintenant, _____ la situation ne devienne irréversible.", "de crainte que", ["pourvu que", "attendu que", "tandis que"], "« De crainte que » (+ ne explétif + subjonctif) exprime un risque à éviter."),
        ("b2_connecteurs_b2", "_____ les résultats sont encourageants, il reste encore plusieurs étapes à franchir.", "Certes", ["Pourtant", "Or", "Néanmoins"], "« Certes » introduit une concession qui sera nuancée dans la proposition suivante."),
        ("b2_connecteurs_b2", "L'accord a été signé ; _____, son application concrète prendra plusieurs mois.", "toutefois", ["par conséquent", "puisque", "de sorte que"], "« Toutefois » introduit une restriction ou une réserve de registre soutenu.")
    ]

    b2_vocab_quebec = [
        ("b2_lexique_soutenu", "Dans un rapport officiel au Québec, que signifie l'expression « mettre l'accent sur une priorité » ?", "Insister particulièrement sur un point essentiel", ["Ignorer un problème secondaire", "Reporter une décision à plus tard", "Critiquer sévèrement un collègue"], "« Mettre l'accent sur » signifie souligner l'importance primordiale d'un élément.", "Dans notre plan stratégique, nous devons mettre l'accent sur la formation continue des employés."),
        ("b2_lexique_soutenu", "Si un chroniqueur québécois affirme qu'un dossier « tire de la patte », cela veut dire qu'il :", "Prend du retard / progresse difficilement", ["Avance beaucoup plus vite que prévu", "Est définitivement résolu", "Coûte moins cher que le budget"], "« Tirer de la patte » est une expression imagée très courante au Québec pour dire qu'un projet accuse du retard.", "Malgré les promesses du ministère, la rénovation de l'hôpital tire encore de la patte."),
        ("b2_lexique_soutenu", "Au Québec, dans le milieu du travail ou des médias, que désigne un « enjeu de taille » ?", "Un défi majeur et complexe à relever", ["Un conflit lié aux vêtements", "Une erreur comptable mineure", "Une réunion de courte durée"], "Un « enjeu de taille » désigne une question cruciale ayant des conséquences importantes.", "La pénurie de main-d'œuvre demeure un enjeu de taille pour les entreprises québécoises."),
        ("b2_lexique_soutenu", "Que signifie « pallier un manque » en français soigné ?", "Compenser ou remédier à une insuffisance", ["Aggraver une situation difficile", "Dissimuler une erreur volontaire", "Refuser toute forme d'aide"], "Attention à la construction directe : on dit « pallier quelque chose » (et non « pallier à »).", "Pour pallier le manque de personnel, l'établissement a ouvert de nouveaux postes."),
        ("b2_lexique_soutenu", "Si un projet est qualifié de « caduc » dans un texte juridique ou administratif, il est :", "Périmé / n'a plus de valeur légale", ["Extrêmement rentable", "Tout à fait novateur", "Obligatoire pour tous"], "« Caduc » signifie qui est devenu nul, périmé ou sans effet.", "Ce règlement datant de vingt ans est désormais considéré comme caduc."),
        ("b2_lexique_soutenu", "Au Québec, lorsqu'on parle de « pérenniser » un programme communautaire, on souhaite :", "Assurer sa durée et sa stabilité à long terme", ["Mettre fin à son financement", "Réduire son équipe de moitié", "Le transférer à l'étranger"], "« Pérenniser » signifie rendre durable, inscrire dans la continuité.", "Le gouvernement souhaite pérenniser le financement des organismes d'aide aux nouveaux arrivants."),
        ("b2_lexique_soutenu", "Dans une discussion animée au Québec, que signifie « faire la part des choses » ?", "Analyser objectivement en distinguant le vrai du faux", ["Partager un repas équitablement", "Prendre parti sans réfléchir", "Abandonner la discussion"], "« Faire la part des choses » signifie juger avec discernement et nuance.", "Face aux rumeurs sur les réseaux sociaux, il faut savoir faire la part des choses."),
        ("b2_lexique_soutenu", "Que veut dire l'expression « être à même de » dans un contexte professionnel ?", "Être en mesure de / avoir la capacité de", ["Être opposé à une idée", "Être sur le point de démissionner", "Être hésitant face à un choix"], "« Être à même de » est une locution soutenue signifiant « être capable de ».", "Grâce à son expérience, elle est tout à fait à même de diriger cette équipe.")
    ]

    speakers = [
        "La directrice", "Le chroniqueur", "La chercheuse", "Le porte-parole",
        "L'analyste", "La conseillère", "Le député", "La professeure",
        "L'expert", "La journaliste", "Le responsable", "La présidente",
