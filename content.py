"""Static content: self-assessment questionnaires, helplines, and seed data.

IMPORTANT: verify every phone number and listing for your country/campus
before going live. Admins can edit professionals and articles in the dashboard.
"""

# ---------------------------------------------------------------------------
# Crisis / emergency helplines (shown on every page footer and crisis page)
# ---------------------------------------------------------------------------
HELPLINES = [
    {"name": "Emergency services (Police / Ambulance)", "number": "112", "note": "Immediate danger to life"},
    {"name": "RBC Health Hotline (toll-free)", "number": "114", "note": "Health and mental health information, Rwanda"},
    {"name": "Isange One Stop Centre", "number": "3029", "note": "Gender-based violence and abuse support"},
    {"name": "Child Helpline", "number": "116", "note": "Support for children and young people"},
]

# ---------------------------------------------------------------------------
# Self-assessments (validated, free-to-use screening tools)
# ---------------------------------------------------------------------------
FREQ_OPTIONS = [
    (0, "Not at all"),
    (1, "Several days"),
    (2, "More than half the days"),
    (3, "Nearly every day"),
]

WHO5_OPTIONS = [
    (5, "All of the time"),
    (4, "Most of the time"),
    (3, "More than half of the time"),
    (2, "Less than half of the time"),
    (1, "Some of the time"),
    (0, "At no time"),
]

ASSESSMENTS = {
    "phq9": {
        "name": "PHQ-9 Mood Check",
        "short": "Depression screening",
        "about": "The Patient Health Questionnaire (PHQ-9) is a widely used screening tool for symptoms of depression.",
        "prompt": "Over the last 2 weeks, how often have you been bothered by any of the following problems?",
        "options": FREQ_OPTIONS,
        "questions": [
            "Little interest or pleasure in doing things",
            "Feeling down, depressed, or hopeless",
            "Trouble falling or staying asleep, or sleeping too much",
            "Feeling tired or having little energy",
            "Poor appetite or overeating",
            "Feeling bad about yourself, or that you are a failure or have let yourself or your family down",
            "Trouble concentrating on things, such as reading or watching television",
            "Moving or speaking so slowly that other people could have noticed, or being so fidgety or restless that you have been moving around a lot more than usual",
            "Thoughts that you would be better off dead, or of hurting yourself in some way",
        ],
        "max": 27,
        "bands": [
            (4, "Minimal", "success", "Your answers suggest minimal symptoms. Keep looking after your routines, sleep, and connections."),
            (9, "Mild", "info", "Your answers suggest mild symptoms. Self-care strategies and checking in again in two weeks can help."),
            (14, "Moderate", "warning", "Your answers suggest moderate symptoms. We recommend talking with a counsellor or health professional."),
            (19, "Moderately severe", "danger", "Your answers suggest moderately severe symptoms. Please reach out to a counsellor or doctor soon."),
            (27, "Severe", "danger", "Your answers suggest severe symptoms. Please contact a mental health professional as soon as possible."),
        ],
        "risk_item": 8,  # zero-based index of the self-harm question
    },
    "gad7": {
        "name": "GAD-7 Anxiety Check",
        "short": "Anxiety screening",
        "about": "The Generalized Anxiety Disorder scale (GAD-7) is a brief screening tool for symptoms of anxiety.",
        "prompt": "Over the last 2 weeks, how often have you been bothered by the following problems?",
        "options": FREQ_OPTIONS,
        "questions": [
            "Feeling nervous, anxious, or on edge",
            "Not being able to stop or control worrying",
            "Worrying too much about different things",
            "Trouble relaxing",
            "Being so restless that it is hard to sit still",
            "Becoming easily annoyed or irritable",
            "Feeling afraid as if something awful might happen",
        ],
        "max": 21,
        "bands": [
            (4, "Minimal", "success", "Your answers suggest minimal anxiety. Keep using what works for you."),
            (9, "Mild", "info", "Your answers suggest mild anxiety. Breathing exercises, routines, and talking to someone you trust can help."),
            (14, "Moderate", "warning", "Your answers suggest moderate anxiety. Consider speaking with a counsellor."),
            (21, "Severe", "danger", "Your answers suggest severe anxiety. Please reach out to a mental health professional."),
        ],
        "risk_item": None,
    },
    "who5": {
        "name": "WHO-5 Wellbeing Index",
        "short": "General wellbeing",
        "about": "The WHO-5 Wellbeing Index is a short measure of current mental wellbeing. Higher scores mean better wellbeing.",
        "prompt": "Over the last 2 weeks, how often has the following been true for you?",
        "options": WHO5_OPTIONS,
        "questions": [
            "I have felt cheerful and in good spirits",
            "I have felt calm and relaxed",
            "I have felt active and vigorous",
            "I woke up feeling fresh and rested",
            "My daily life has been filled with things that interest me",
        ],
        "max": 100,
        "scale": 4,  # raw score x4 = percentage
        "reverse": True,  # higher is better
        "bands": [
            (28, "Low wellbeing", "danger", "Your wellbeing score is low. It would be a good idea to talk with a counsellor or doctor."),
            (50, "Below average", "warning", "Your wellbeing score is below average. Consider extra self-care and speaking with someone you trust or a counsellor."),
            (100, "Good wellbeing", "success", "Your wellbeing score looks good. Keep doing what supports you."),
        ],
        "risk_item": None,
    },
}


def score_assessment(kind, answers):
    """Return (score, band_label, band_color, band_message) for a list of int answers."""
    spec = ASSESSMENTS[kind]
    score = sum(answers) * spec.get("scale", 1)
    for upper, label, color, message in spec["bands"]:
        if score <= upper:
            return score, label, color, message
    upper, label, color, message = spec["bands"][-1]
    return score, label, color, message


MOOD_LABELS = {1: "Very low", 2: "Low", 3: "Okay", 4: "Good", 5: "Very good"}
MOOD_EMOJI = {1: "😢", 2: "🙁", 3: "😐", 4: "🙂", 5: "😄"}
MOOD_TAGS = ["Studies", "Family", "Friends", "Relationship", "Health", "Money", "Sleep", "Work", "Exercise", "Faith", "Loneliness"]

# ---------------------------------------------------------------------------
# Seed articles (format: blank line = new paragraph, "## " heading, "- " bullet)
# ---------------------------------------------------------------------------
SEED_ARTICLES = [
    {
        "slug": "understanding-depression",
        "title": "Understanding Depression",
        "category": "Depression",
        "summary": "What depression is, common signs, and the first steps you can take if you recognise them in yourself.",
        "body": """Depression is more than feeling sad for a day or two. It is a common health condition that affects how a person feels, thinks, and handles daily activities such as studying, sleeping, and eating. It can affect anyone, and it is treatable.

## Common signs

- Feeling sad, empty, or hopeless most of the day, for two weeks or more
- Losing interest in things you used to enjoy
- Changes in sleep: sleeping much more or much less than usual
- Low energy and difficulty concentrating
- Changes in appetite or weight
- Feeling worthless or excessively guilty
- Thoughts of death or of hurting yourself

## What can help

Depression usually improves with the right support. Talking therapies (such as cognitive behavioural therapy), support from family and friends, physical activity, and in some cases medication prescribed by a doctor are all effective.

Small daily actions matter: keep a regular sleep schedule, eat regular meals, step outside for a short walk, and tell one trusted person how you are really feeling.

## When to get help

If symptoms last longer than two weeks or make it hard to study, work, or look after yourself, speak to a counsellor or doctor. If you have thoughts of ending your life, contact emergency services or a crisis line immediately. You do not have to wait until things get worse.""",
    },
    {
        "slug": "understanding-anxiety",
        "title": "Understanding Anxiety",
        "category": "Anxiety",
        "summary": "Why anxiety happens, how it shows up in the body and mind, and practical ways to calm it.",
        "body": """Anxiety is the body's natural alarm system. A little anxiety before an exam or interview can help you focus. It becomes a problem when worry is constant, hard to control, and starts to get in the way of daily life.

## How anxiety can feel

- Racing heart, fast breathing, or tight chest
- Constant worrying or expecting the worst
- Restlessness and trouble sitting still
- Difficulty sleeping
- Avoiding places or situations that feel stressful
- Sudden waves of intense fear (panic attacks)

## Practical ways to cope

Slow breathing tells your nervous system that you are safe. Try breathing in for 4 seconds, holding for 4, and breathing out for 6. Repeat for two minutes.

Notice your thoughts without believing all of them. Ask: "What is the evidence? What would I tell a friend in this situation?"

Reduce caffeine and energy drinks, keep moving your body, and break big tasks into small steps.

## When to get help

If anxiety stops you from attending class, sleeping, or enjoying life, a counsellor can help. Anxiety responds very well to treatment.""",
    },
    {
        "slug": "managing-academic-stress",
        "title": "Managing Academic Stress",
        "category": "Stress",
        "summary": "Exams, deadlines, and pressure to succeed: strategies that help students stay balanced.",
        "body": """University life brings deadlines, exams, financial pressure, and big decisions about the future. Some stress is normal, but long-term stress can affect your sleep, health, and grades.

## Signs that stress is building up

- Headaches, stomach problems, or muscle tension
- Irritability or feeling overwhelmed
- Procrastinating and then panicking
- Trouble sleeping or sleeping too much

## Strategies that work

- Plan your week: write down deadlines and break each task into small steps
- Use focused study blocks of 25 to 45 minutes followed by short breaks
- Protect your sleep, especially before exams; all-night studying reduces memory
- Move every day, even a 10-minute walk helps
- Study with others and ask lecturers for help early
- Limit comparison with classmates; everyone's path is different

## Remember

Your worth is not defined by a grade. If stress feels unmanageable, the university counselling service is there for exactly this reason. Asking for help is a sign of strength.""",
    },
    {
        "slug": "sleep-and-mental-health",
        "title": "Sleep and Mental Health",
        "category": "Wellbeing",
        "summary": "How sleep affects your mood and simple habits for better rest.",
        "body": """Sleep and mental health are closely linked. Poor sleep can make stress, anxiety, and low mood worse, and those feelings can in turn make it harder to sleep.

## Habits for better sleep

- Go to bed and wake up at about the same time every day
- Put your phone away 30 to 60 minutes before bed
- Avoid caffeine in the afternoon and evening
- Keep your room dark, quiet, and cool
- If you cannot sleep after 20 minutes, get up and do something calm, then try again
- Get daylight in the morning

## A simple wind-down routine

Dim the lights, write down tomorrow's to-do list so your mind can let go of it, and try slow breathing or gentle stretching.

If sleep problems last more than a few weeks, talk to a health professional.""",
    },
    {
        "slug": "how-to-support-a-friend",
        "title": "How to Support a Friend Who Is Struggling",
        "category": "Support",
        "summary": "What to say, what to avoid, and how to help a friend find support.",
        "body": """You do not need to be an expert to help a friend. Listening with care can make a real difference.

## How to start the conversation

Choose a quiet, private moment. You might say: "I've noticed you seem a bit down lately. How are you really doing?"

## Helpful things to do

- Listen without judging or rushing to fix things
- Acknowledge their feelings: "That sounds really hard"
- Ask how you can help
- Encourage them to talk to a counsellor and offer to go with them
- Check in again after a few days

## Things to avoid

- Saying "just think positive" or "others have it worse"
- Promising to keep a secret if they are at risk of harm
- Trying to handle a crisis alone

## If you are worried about their safety

If your friend talks about suicide or self-harm, take it seriously. Ask directly if they are thinking about ending their life; asking does not put the idea in their head. Stay with them and contact emergency services or a crisis line.""",
    },
    {
        "slug": "grounding-and-breathing",
        "title": "Grounding and Breathing Techniques",
        "category": "Coping skills",
        "summary": "Quick exercises you can use anywhere when you feel overwhelmed or panicky.",
        "body": """When emotions feel overwhelming, grounding techniques bring your attention back to the present moment.

## 5-4-3-2-1 grounding

Look around and name:

- 5 things you can see
- 4 things you can touch
- 3 things you can hear
- 2 things you can smell
- 1 thing you can taste

## Box breathing

Breathe in for 4 seconds, hold for 4, breathe out for 4, hold for 4. Repeat four times.

## Physical grounding

Press your feet firmly into the floor. Hold something cold. Stretch your arms and shoulders slowly.

Practise these when you are calm so they are easier to use when you need them. You can also try the breathing exercise on this website.""",
    },
    {
        "slug": "when-and-how-to-seek-help",
        "title": "When and How to Seek Professional Help",
        "category": "Support",
        "summary": "Knowing when it's time to talk to a professional and what to expect.",
        "body": """Many people wait a long time before seeking help for their mental health. Getting support early often leads to better outcomes.

## Consider seeking help if

- Difficult feelings last more than two weeks
- You are struggling to study, work, or look after yourself
- You are using alcohol or drugs to cope
- Relationships are suffering
- You have thoughts of self-harm or suicide (seek help immediately)

## Where to start

- Your university counselling or student wellbeing office
- A health centre or doctor
- A psychologist or counsellor
- A national helpline

## What to expect

A first appointment is usually a conversation about what you are experiencing. Counsellors keep what you share confidential, except where there is a serious risk to your safety or someone else's. You can use the Professional Support page on this site to request an appointment.""",
    },
]

# Sample listings. Replace with verified details in Admin > Professionals.
SEED_PROFESSIONALS = [
    {
        "name": "University Counselling Office",
        "title": "Student Counselling Service",
        "organization": "Your University (edit in Admin)",
        "specialties": "Academic stress, anxiety, depression, adjustment",
        "location": "Main campus, Student Affairs building",
        "phone": "",
        "email": "",
        "online": True,
    },
    {
        "name": "Peer Support Team",
        "title": "Trained peer supporters",
        "organization": "Student Wellbeing Club (edit in Admin)",
        "specialties": "Listening, loneliness, settling in",
        "location": "Online and on campus",
        "phone": "",
        "email": "",
        "online": True,
    },
    {
        "name": "Clinical Psychologist (sample listing)",
        "title": "Clinical Psychologist",
        "organization": "Partner clinic (edit in Admin)",
        "specialties": "Depression, trauma, anxiety disorders",
        "location": "Kigali",
        "phone": "",
        "email": "",
        "online": False,
    },
]
