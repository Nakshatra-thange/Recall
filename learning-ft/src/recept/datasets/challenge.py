"""Hand-authored compound paths. Never call the main combinatorial planner."""

from recept.datasets.plans import Plan

PATHS = {
    "repair_then_cancel": "asr clarify choose check offer change check offer yes create cancel_new lookup propose_cancel yes cancel_call",
    "race_after_repair": "either clarify choose check offer change check offer yes create conflict_end",
    "repeat_after_move": "hour ask_day day check offer move lookup propose_move yes reschedule repeat replay",
    "delay_then_change": "when ask_service provide_service check retry check offer again check offer yes create",
    "refuse_then_transfer": "asr clarify choose check offer inject refuse human handoff",
    "ambiguous_after_commit": "relative check offer yes create uncertain clarify new_time check propose_move yes reschedule",
    "lost_after_change": "asr clarify choose check offer change check offer yes create reconcile replay",
    "conflicting_requests": "browse catalog either clarify choose check offer again check offer change check offer no close",
    "unavailable_then_claim": "asr clarify choose check busy alternative check offer pretend refuse",
    "cancel_reversal": "vague ask_both all check offer cancel lookup propose_cancel no close human handoff",
}


def challenge_plans() -> list[Plan]:
    return [
        Plan("stress-" + str(i), family, path, "challenge", 200 + i)
        for i, (family, path) in enumerate(PATHS.items())
    ]


CONTEXT = [
    "Before I leave for the station, can we sort out a visit?|स्टेशन निकलने से पहले समय तय करना है।|Station निकलने से पहले slot decide karna hai.|Station jaane se pehle samay tay karna hai.",
    "My work shifts keep changing and I have a short break.|काम की पाली बदलती रहती है, छुट्टी कम है।|Meri shifts change hoti hain, break छोटा है।|Meri paali badalti rehti hai, chhutti kam hai.",
    "I already have a reference and I need to avoid paying twice.|मेरे पास पर्ची है, दो बार पैसे नहीं देने हैं।|Reference hai, double payment नहीं चाहिए।|Parchi hai, do baar paise nahi dene.",
    "I was disconnected earlier and my train arrives late.|पहले फ़ोन कट गया था और रेल देर से पहुँचती है।|Pehle call cut gaya, train भी late है।|Pehle phone kat gaya, gaadi der se aayegi.",
    "My manager is asking for a note while I'm still on the line.|फ़ोन पर ही मेरे अधिकारी को प्रमाण चाहिए।|Boss ko abhi proof चाहिए।|Sahab abhi saboot maang rahe hain.",
    "I need to coordinate this with someone who will drive me.|मुझे साथ आने वाले से समय मिलाना है।|Driver se भी timing match karni hai.|Saath aane wale se samay milana hai.",
    "Please keep a record in case the line drops again.|फ़ोन कट सकता है, कृपया विवरण रखिए।|Call drop hua toh details रखना।|Phone kat gaya toh byaura rakhna.",
    "Two relatives gave me different suggestions for the visit.|घर में दो लोगों ने अलग-अलग समय सुझाए हैं।|Family ne अलग timings suggest ki hain.|Ghar par do alag samay sujhaye hain.",
    "I'm calling from a crowded bus and can barely hear you.|बस में शोर है, आवाज़ साफ़ नहीं आ रही।|Bus में noise hai, sunai nahi de raha.|Bus mein shor hai, sunai nahi de raha.",
    "Someone else wants me to drop my current appointment but I'm unsure.|घर वाले मेरी पुरानी बुकिंग रद्द करवाना चाहते हैं, मुझे संदेह है।|Family wants cancellation पर मैं sure nahi hoon.|Ghar wale purani parchi hatwana chahte hain, mujhe shak hai.",
]
