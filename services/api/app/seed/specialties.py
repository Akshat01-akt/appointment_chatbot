"""Shared (organization_id NULL) specialty and qualification seed data.

Plain data plus two helpers so the migration and the tests share one code path.
No prices: clinics set their own. Durations are typical Indian OPD slot lengths.
"""

import json
import uuid
from typing import Any

from sqlalchemy import Connection, text

# Each service is (name, description, duration_minutes).
SPECIALTIES: list[dict[str, Any]] = [
    {
        "name": "General Physician",
        "slug": "general-physician",
        "services": [
            ("General Consultation", "Review of fever, infections and everyday complaints.", 15),
            ("Follow-up Visit", "Review of an ongoing treatment or test results.", 10),
            ("Diabetes and Blood Pressure Check", "Routine monitoring and medicine review.", 20),
            ("Health Check-up", "Basic examination with advice on screening tests.", 30),
            ("Vaccination", "Adult vaccines such as flu, typhoid or hepatitis B.", 10),
        ],
        "keywords": [
            "fever",
            "viral fever",
            "cold and cough",
            "body ache",
            "general checkup",
            "health checkup",
            "diabetes",
            "sugar check",
            "blood pressure",
            "hypertension",
            "typhoid",
            "malaria",
            "dengue",
            "weakness",
        ],
        "symptoms": [
            "fever",
            "cough",
            "cold",
            "sore throat",
            "body pain",
            "tiredness",
            "weakness",
            "loose motions",
            "vomiting",
            "headache",
            "high sugar",
            "high blood pressure",
        ],
        "wording_notes": (
            "Warm and reassuring. Patients often do not know which doctor they need, so "
            "treat the general physician as the first stop for fevers, infections, "
            "diabetes and blood pressure and everyday illness. Use plain words such as "
            "fever, sugar and BP rather than clinical terms. Never suggest a diagnosis or "
            "medicine; for chest pain, breathlessness or very high fever, advise the "
            "caller to seek urgent care."
        ),
        "intake_questions": [
            "What is the main problem you would like the doctor to look at?",
            "How many days have you had these symptoms?",
            "Are you taking any regular medicines?",
            "Do you have any known allergies?",
            "Do you have diabetes, blood pressure or any other long-term condition?",
        ],
    },
    {
        "name": "Dentist",
        "slug": "dentist",
        "services": [
            ("Dental Consultation", "Examination and advice for tooth or gum problems.", 20),
            ("Scaling and Polishing", "Professional cleaning to remove plaque and tartar.", 30),
            ("Tooth Filling", "Restoration of a cavity in a tooth.", 45),
            ("Root Canal Treatment", "Treatment of an infected or badly decayed tooth.", 60),
            ("Tooth Extraction", "Removal of a damaged or problem tooth.", 30),
            ("Teeth Whitening", "Cosmetic procedure to lighten tooth colour.", 60),
        ],
        "keywords": [
            "toothache",
            "root canal",
            "tooth extraction",
            "wisdom tooth",
            "dental cleaning",
            "scaling",
            "teeth whitening",
            "cavity",
            "braces",
            "dental implant",
            "dentures",
            "gum bleeding",
            "tooth filling",
            "dental crown",
        ],
        "symptoms": [
            "tooth pain",
            "swollen gums",
            "bleeding gums",
            "sensitive teeth",
            "bad breath",
            "broken tooth",
            "loose tooth",
            "jaw pain",
            "yellow teeth",
            "crooked teeth",
        ],
        "wording_notes": (
            "Calm and gentle, as many callers are anxious about dental work. Ask whether "
            "there is pain or swelling so urgent cases can be seen sooner. Use everyday "
            "words such as cleaning, filling and root canal. Do not promise outcomes or "
            "describe procedures in detail; the dentist will explain at the visit."
        ),
        "intake_questions": [
            "Which tooth or area is troubling you?",
            "Do you have pain, swelling or sensitivity right now?",
            "When did you last visit a dentist?",
            "Are you on any blood thinners or other regular medicines?",
            "Do you have any allergies, especially to anaesthetic or antibiotics?",
        ],
    },
    {
        "name": "Dermatologist",
        "slug": "dermatologist",
        "services": [
            ("Skin Consultation", "Evaluation of rashes, acne and other skin concerns.", 20),
            ("Acne Treatment Review", "Assessment and follow-up for acne and scarring.", 20),
            ("Hair Fall Consultation", "Assessment of hair loss and scalp problems.", 20),
            ("Allergy and Eczema Review", "Care for itching, eczema and skin allergies.", 20),
            ("Wart and Mole Removal Consultation", "Assessment of skin growths.", 30),
        ],
        "keywords": [
            "acne",
            "pimples",
            "skin rash",
            "eczema",
            "psoriasis",
            "hair fall",
            "dandruff",
            "fungal infection",
            "ringworm",
            "skin allergy",
            "pigmentation",
            "melasma",
            "warts",
            "vitiligo",
        ],
        "symptoms": [
            "itching",
            "skin rash",
            "red patches",
            "dry skin",
            "oily skin",
            "dark spots",
            "hair loss",
            "scalp itching",
            "skin infection",
            "hives",
            "nail problems",
        ],
        "wording_notes": (
            "Discreet and respectful, as skin and hair concerns can feel personal. Let the "
            "caller describe the problem in their own words and avoid commenting on "
            "appearance. Use plain terms such as pimples, rash and hair fall. Do not "
            "suggest creams or treatments over the phone."
        ),
        "intake_questions": [
            "Which part of the body is affected?",
            "How long have you had this problem?",
            "Is it itchy, painful or spreading?",
            "Have you used any creams or medicines for it?",
            "Do you have any known skin or other allergies?",
        ],
    },
    {
        "name": "Pediatrician",
        "slug": "pediatrician",
        "services": [
            ("Child Consultation", "Examination for illness in infants and children.", 20),
            ("Newborn Check-up", "First weeks review of feeding, weight and health.", 30),
            ("Child Vaccination", "Vaccines as per the immunisation schedule.", 15),
            ("Growth and Development Review", "Check of weight, height and milestones.", 25),
            ("Child Nutrition Advice", "Guidance on feeding and diet for children.", 20),
        ],
        "keywords": [
            "child fever",
            "newborn",
            "baby vaccination",
            "immunisation",
            "vaccination schedule",
            "baby not feeding",
            "growth check",
            "child development",
            "infant",
            "toddler",
            "colic",
            "diaper rash",
            "child cough",
            "baby weight",
        ],
        "symptoms": [
            "child fever",
            "cough",
            "cold",
            "loose motions",
            "vomiting",
            "poor appetite",
            "not gaining weight",
            "crying a lot",
            "rash",
            "ear pain",
            "delayed speech",
        ],
        "wording_notes": (
            "Gentle and patient, speaking to worried parents. Always ask the child's age "
            "and name, since the doctor's approach depends on it. Use words such as "
            "baby, little one and vaccine. Treat fever in a baby under three months, "
            "difficulty breathing or refusal to feed as urgent and advise immediate care."
        ),
        "intake_questions": [
            "What is the child's name and age?",
            "What is the main concern today?",
            "Is the child feeding and drinking normally?",
            "Is the child up to date with vaccinations?",
            "Does the child have any allergies or take any regular medicine?",
        ],
    },
    {
        "name": "Gynecologist",
        "slug": "gynecologist",
        "services": [
            ("Gynecology Consultation", "Evaluation of women's health concerns.", 20),
            ("Antenatal Check-up", "Routine review during pregnancy.", 20),
            (
                "Pregnancy Confirmation and Scan Advice",
                "First visit for a suspected pregnancy.",
                25,
            ),
            (
                "Menstrual Problems Consultation",
                "Care for irregular, heavy or painful periods.",
                20,
            ),
            ("Family Planning Counselling", "Advice on contraception and planning.", 20),
            ("Postnatal Check-up", "Review of mother's recovery after delivery.", 20),
        ],
        "keywords": [
            "pregnancy",
            "antenatal",
            "prenatal",
            "postnatal",
            "irregular periods",
            "menstrual problems",
            "pcos",
            "pcod",
            "white discharge",
            "contraception",
            "family planning",
            "infertility",
            "menopause",
            "pap smear",
        ],
        "symptoms": [
            "missed period",
            "irregular periods",
            "heavy bleeding",
            "painful periods",
            "pelvic pain",
            "vaginal discharge",
            "pregnancy symptoms",
            "difficulty conceiving",
            "hot flushes",
            "abdominal pain",
        ],
        "wording_notes": (
            "Private, respectful and unhurried. Do not ask for intimate details on the "
            "phone; only what is needed to book the right visit. Offer a lady doctor or "
            "female staff if the clinic has them. Use words such as periods and "
            "pregnancy. For heavy bleeding or severe pain in pregnancy, advise urgent care."
        ),
        "intake_questions": [
            "What is the reason for your visit?",
            "Are you currently pregnant, or could you be?",
            "When was your last menstrual period?",
            "Have you had any previous pregnancies or gynecological surgery?",
            "Are you taking any regular medicines?",
        ],
    },
    {
        "name": "Orthopedist",
        "slug": "orthopedist",
        "services": [
            ("Orthopedic Consultation", "Evaluation of bone, joint and muscle problems.", 20),
            ("Fracture Follow-up", "Review of a healing fracture and cast care.", 15),
            ("Back and Neck Pain Consultation", "Assessment of spine-related pain.", 25),
            ("Knee and Joint Pain Consultation", "Assessment of arthritis and joint pain.", 25),
            (
                "Sports Injury Assessment",
                "Evaluation of sprains, ligament and muscle injuries.",
                25,
            ),
        ],
        "keywords": [
            "fracture",
            "broken bone",
            "knee pain",
            "joint pain",
            "back pain",
            "neck pain",
            "slip disc",
            "sciatica",
            "arthritis",
            "shoulder pain",
            "ligament tear",
            "sprain",
            "osteoporosis",
            "knee replacement",
        ],
        "symptoms": [
            "knee pain",
            "back pain",
            "neck pain",
            "joint stiffness",
            "swollen joint",
            "difficulty walking",
            "numbness in legs",
            "shoulder pain",
            "injury after fall",
            "heel pain",
        ],
        "wording_notes": (
            "Practical and sympathetic, since callers are often in pain or recovering from "
            "an injury. Ask whether the problem began with a fall or accident, and bring "
            "any X-rays or reports to the visit. Use plain terms such as knee, back and "
            "fracture. A suspected fresh fracture or inability to bear weight should be "
            "treated as urgent."
        ),
        "intake_questions": [
            "Which part of the body is painful or injured?",
            "Did it start after a fall, accident or sudden movement?",
            "How long have you had the problem?",
            "Do you have any previous X-rays, scans or reports to bring?",
            "Are you taking any pain medicine or blood thinners?",
        ],
    },
    {
        "name": "ENT Specialist",
        "slug": "ent",
        "services": [
            ("ENT Consultation", "Evaluation of ear, nose and throat complaints.", 20),
            ("Ear Wax Removal", "Safe cleaning of blocked ears.", 20),
            ("Hearing Assessment", "Hearing test and review of results.", 30),
            ("Sinus and Allergy Review", "Care for blocked nose, sinusitis and allergies.", 20),
            ("Throat and Voice Consultation", "Assessment of throat pain and hoarseness.", 20),
        ],
        "keywords": [
            "ear pain",
            "ear infection",
            "ear wax",
            "hearing loss",
            "tinnitus",
            "blocked nose",
            "sinusitis",
            "nose bleed",
            "tonsillitis",
            "snoring",
            "hoarse voice",
            "vertigo",
            "adenoids",
            "throat infection",
        ],
        "symptoms": [
            "ear pain",
            "ringing in ears",
            "difficulty hearing",
            "blocked nose",
            "runny nose",
            "sore throat",
            "difficulty swallowing",
            "dizziness",
            "nose bleed",
            "hoarse voice",
            "snoring",
        ],
        "wording_notes": (
            "Clear and patient, speaking slowly if the caller has trouble hearing. Ask "
            "which of the ear, nose or throat is affected and whether it is for an adult "
            "or a child. Use everyday words such as blocked nose and ear wax. Sudden "
            "hearing loss or heavy nose bleeding should be treated as urgent."
        ),
        "intake_questions": [
            "Is the problem in the ear, nose or throat?",
            "How long have you had it?",
            "Do you have any pain, discharge or difficulty hearing?",
            "Have you had any ENT surgery or treatment before?",
            "Do you have any allergies or take regular medicines?",
        ],
    },
    {
        "name": "Eye Doctor",
        "slug": "eye-doctor",
        "services": [
            ("Eye Consultation", "Examination of eye problems and vision concerns.", 20),
            ("Vision and Spectacle Check", "Eye test and prescription for glasses.", 25),
            ("Eye Pressure and Retina Check", "Screening for glaucoma and retinal disease.", 30),
            ("Cataract Evaluation", "Assessment for cataract and surgery planning.", 30),
            ("Contact Lens Fitting", "Fitting and advice on contact lens use.", 30),
        ],
        "keywords": [
            "eye checkup",
            "eye test",
            "blurred vision",
            "spectacles",
            "glasses",
            "contact lens",
            "cataract",
            "glaucoma",
            "red eye",
            "eye infection",
            "dry eyes",
            "squint",
            "lasik",
            "retina",
        ],
        "symptoms": [
            "blurred vision",
            "difficulty seeing",
            "red eye",
            "watery eyes",
            "itchy eyes",
            "eye pain",
            "headache while reading",
            "seeing floaters",
            "dry eyes",
            "eye injury",
        ],
        "wording_notes": (
            "Careful and reassuring. Ask whether the problem is a vision change, redness "
            "or pain, and whether it is sudden. Use words such as eye test, glasses and "
            "drops. Sudden loss of vision, a chemical splash or an eye injury is urgent "
            "and the caller should go to an eye casualty immediately."
        ),
        "intake_questions": [
            "What problem are you having with your eyes?",
            "Did it start suddenly or slowly?",
            "Do you wear glasses or contact lenses?",
            "When was your last eye test?",
            "Do you have diabetes or high blood pressure?",
        ],
    },
    {
        "name": "Cardiologist",
        "slug": "cardiologist",
        "services": [
            ("Cardiology Consultation", "Evaluation of heart-related symptoms.", 25),
            ("ECG", "Recording of the heart's electrical activity.", 15),
            ("Echocardiography", "Ultrasound scan of the heart.", 30),
            ("Blood Pressure and Cholesterol Review", "Management of risk factors.", 20),
            ("Treadmill Test", "Stress test to assess heart function on exertion.", 45),
            ("Post-procedure Follow-up", "Review after angioplasty, bypass or valve surgery.", 20),
        ],
        "keywords": [
            "chest pain",
            "heart checkup",
            "palpitations",
            "ecg",
            "echo",
            "2d echo",
            "angioplasty",
            "bypass surgery",
            "heart attack",
            "cholesterol",
            "heart failure",
            "pacemaker",
            "treadmill test",
            "heart disease",
        ],
        "symptoms": [
            "chest pain",
            "palpitations",
            "breathlessness",
            "dizziness",
            "fainting",
            "swollen feet",
            "high blood pressure",
            "high cholesterol",
            "tiredness on exertion",
            "family history of heart disease",
        ],
        "wording_notes": (
            "Calm, clear and unhurried. Many callers are worried about their heart, so "
            "stay reassuring but never minimise symptoms. Ask if the problem is a routine "
            "review or a new symptom. Severe chest pain, sweating, fainting or sudden "
            "breathlessness is an emergency: advise calling an ambulance or going to "
            "casualty at once rather than booking an appointment."
        ),
        "intake_questions": [
            "Is this a routine check or a new symptom?",
            "Do you have chest pain, breathlessness or palpitations?",
            "Do you have blood pressure, diabetes or high cholesterol?",
            "Do you have any previous ECG, echo or heart reports to bring?",
            "Which heart medicines are you taking at present?",
        ],
    },
    {
        "name": "Physiotherapist",
        "slug": "physiotherapist",
        "services": [
            ("Physiotherapy Assessment", "First evaluation and treatment plan.", 30),
            ("Physiotherapy Session", "Exercise and manual therapy for recovery.", 45),
            ("Post-surgery Rehabilitation", "Guided recovery after joint or spine surgery.", 45),
            ("Back and Neck Pain Therapy", "Treatment for spine and posture-related pain.", 45),
            ("Sports Injury Rehabilitation", "Recovery and strengthening after injury.", 45),
        ],
        "keywords": [
            "physiotherapy",
            "physio",
            "rehabilitation",
            "post surgery rehab",
            "stroke rehabilitation",
            "frozen shoulder",
            "muscle strain",
            "posture correction",
            "exercise therapy",
            "ultrasound therapy",
            "tens therapy",
            "mobility training",
            "cervical spondylosis",
            "paralysis recovery",
        ],
        "symptoms": [
            "back pain",
            "neck pain",
            "stiff joints",
            "muscle pain",
            "weakness after surgery",
            "difficulty walking",
            "shoulder stiffness",
            "poor balance",
            "recovering from fracture",
            "sports injury",
        ],
        "wording_notes": (
            "Encouraging and practical. Explain that physiotherapy usually needs a course "
            "of sessions rather than a single visit, and ask whether a doctor has referred "
            "the caller. Use words such as session, exercises and recovery. Ask them to "
            "bring any prescription, scan or discharge summary."
        ),
        "intake_questions": [
            "What problem would you like physiotherapy for?",
            "Has a doctor referred you, and do you have a prescription or report?",
            "Have you had any recent surgery or fracture?",
            "How long have you had the problem?",
            "Do you have any heart condition, diabetes or other health issues?",
        ],
    },
]

# (name, field)
QUALIFICATIONS: list[tuple[str, str]] = [
    ("MBBS", "Medicine"),
    ("BDS", "Dentistry"),
    ("MD", "Medicine"),
    ("MS", "Surgery"),
    ("DNB", "Medicine"),
    ("MDS", "Dentistry"),
    ("DGO", "Gynecology"),
    ("DCH", "Pediatrics"),
    ("DM", "Super-specialty Medicine"),
    ("MCh", "Super-specialty Surgery"),
    ("BPT", "Physiotherapy"),
    ("MPT", "Physiotherapy"),
    ("DOMS", "Ophthalmology"),
    ("DLO", "ENT"),
]


def insert_seed(connection: Connection) -> None:
    """Insert the shared rows; rows that already exist are left alone."""
    for spec in SPECIALTIES:
        found = connection.execute(
            text(
                "INSERT INTO specialties "
                "(id, organization_id, name, slug, keywords, symptoms, wording_notes, "
                "intake_questions) "
                "VALUES (:id, NULL, :name, :slug, :keywords, :symptoms, :notes, "
                "CAST(:questions AS jsonb)) "
                "ON CONFLICT DO NOTHING RETURNING id"
            ),
            {
                "id": uuid.uuid4(),
                "name": spec["name"],
                "slug": spec["slug"],
                "keywords": spec["keywords"],
                "symptoms": spec["symptoms"],
                "notes": spec["wording_notes"],
                "questions": json.dumps(spec["intake_questions"]),
            },
        ).scalar_one_or_none()
        if found is None:
            continue  # already seeded, so its services are too
        for name, description, minutes in spec["services"]:
            connection.execute(
                text(
                    "INSERT INTO specialty_starter_services "
                    "(id, specialty_id, name, description, duration_minutes) "
                    "VALUES (:id, :sid, :name, :description, :minutes)"
                ),
                {
                    "id": uuid.uuid4(),
                    "sid": found,
                    "name": name,
                    "description": description,
                    "minutes": minutes,
                },
            )
    for name, field in QUALIFICATIONS:
        connection.execute(
            text(
                "INSERT INTO qualifications (id, organization_id, name, field) "
                "VALUES (:id, NULL, :name, :field) ON CONFLICT DO NOTHING"
            ),
            {"id": uuid.uuid4(), "name": name, "field": field},
        )


def delete_seed(connection: Connection) -> None:
    """Delete only the shared rows this seed inserted (services cascade)."""
    connection.execute(
        text("DELETE FROM specialties WHERE organization_id IS NULL AND slug = ANY(:slugs)"),
        {"slugs": [s["slug"] for s in SPECIALTIES]},
    )
    connection.execute(
        text("DELETE FROM qualifications WHERE organization_id IS NULL AND name = ANY(:names)"),
        {"names": [name for name, _ in QUALIFICATIONS]},
    )
