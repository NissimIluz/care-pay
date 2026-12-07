"""Display copy for printable reports in English, Hebrew, and Hindi.

English strings match the report templates exactly. Omitted or unknown languages stay English.
Seeded component names are translated. A name the operator typed is left as stored.
"""

from __future__ import annotations

import copy

LOCALES = ("en", "he", "hi")

PAYEES = {
    "en": {
        "employee": "Employee",
        "national_insurance": "National Insurance",
        "insurance_company": "Insurance company",
        "severance_fund": "Severance account",
    },
    "he": {
        "employee": "עובד",
        "national_insurance": "ביטוח לאומי",
        "insurance_company": "חברת הביטוח",
        "severance_fund": "חשבון פיצויים",
    },
    "hi": {
        "employee": "कर्मचारी",
        "national_insurance": "राष्ट्रीय बीमा",
        "insurance_company": "बीमा कंपनी",
        "severance_fund": "विच्छेद खाता",
    },
}

METHODS = {
    "en": {"bank_transfer": "Bank transfer", "check": "Check", "cash": "Cash"},
    "he": {"bank_transfer": "העברה בנקאית", "check": "צ'ק", "cash": "מזומן"},
    "hi": {"bank_transfer": "बैंक ट्रांसफर", "check": "चेक", "cash": "नकद"},
}

STATUSES = {
    "en": {"open": "Open", "pending_approval": "Pending approval", "closed": "Closed"},
    "he": {"open": "פתוח", "pending_approval": "ממתין לאישור", "closed": "סגור"},
    "hi": {"open": "खुला", "pending_approval": "अनुमोदन लंबित", "closed": "बंद"},
}

ROW_STATUS = {
    "en": {
        "paid": "Paid",
        "partially_paid": "Partially paid",
        "unpaid": "Unpaid",
        "no_payment_due": "No payment due",
    },
    "he": {
        "paid": "שולם",
        "partially_paid": "שולם חלקית",
        "unpaid": "לא שולם",
        "no_payment_due": "אין תשלום",
    },
    "hi": {
        "paid": "भुगतान किया",
        "partially_paid": "आंशिक भुगतान",
        "unpaid": "अवैतनिक",
        "no_payment_due": "कोई भुगतान नहीं",
    },
}

BLOCKERS = {
    "en": {
        "unpaid": "Not marked paid",
        "missing_reference": "Missing reference",
        "missing_cash_date": "Missing cash payment date",
    },
    "he": {
        "unpaid": "לא סומן כשולם",
        "missing_reference": "חסרה אסמכתא",
        "missing_cash_date": "חסר תאריך תשלום במזומן",
    },
    "hi": {
        "unpaid": "भुगतान चिह्नित नहीं",
        "missing_reference": "संदर्भ नहीं है",
        "missing_cash_date": "नकद भुगतान की तारीख नहीं है",
    },
}

COMPONENTS = {
    "en": {
        "base_salary": "Base salary",
        "shabbat": "Shabbat pay",
        "pocket_money": "Pocket money",
        "food": "Food",
        "national_insurance": "National Insurance",
        "health_insurance": "Insurance",
        "severance": "Severance (pitzuim)",
    },
    "he": {
        "base_salary": "שכר בסיס",
        "shabbat": "תשלום שבת",
        "pocket_money": "דמי כיס",
        "food": "כלכלה",
        "national_insurance": "ביטוח לאומי",
        "health_insurance": "ביטוח",
        "severance": "פיצויים",
    },
    "hi": {
        "base_salary": "मूल वेतन",
        "shabbat": "शब्बत भुगतान",
        "pocket_money": "जेब खर्च",
        "food": "भोजन",
        "national_insurance": "राष्ट्रीय बीमा",
        "health_insurance": "बीमा",
        "severance": "विच्छेद",
    },
}

# Template chrome. English values are the phrases the current documents already show.
TEXT = {
    "en": {
        "print": "Print / Save as PDF",
        "print_hint_report": "Use your browser's print dialog to print or save this report as a PDF.",
        "print_hint_payslip": "Use your browser's print dialog to print or save this summary as a PDF.",
        "language": "Language",
        "period": "Period",
        "status": "Status",
        "work_start_date": "Work start date",
        "obligated_days": "Obligated days",
        "of": "of",
        "overdue": "This payment sheet is overdue.",
        "totals_by_payee": "Totals by payee (ILS)",
        "payee_method": "Payee / payment method",
        "to_pay": "To pay",
        "paid": "Paid",
        "remaining": "Remaining",
        "required": "Required",
        "not_selected": "Not selected",
        "employee_deductions": "Employee deductions (adjustment to net pay)",
        "net_of_insurance": (
            "Employee totals are net of insurance deductions. Payment amounts stay gross; "
            "deductions are adjustments, not separate payments."
        ),
        "bank_transfer_heading": "Bank transfer to the employee",
        "amount_to_transfer": "Amount to transfer",
        "ils": "ILS",
        "transfer_note": (
            "Cash and check show what is required, what was paid, and what is left. "
            "Each completed bank transfer is listed with its reference. "
            "The last line is what is still left to pay by bank transfer."
        ),
        "transfer_exceeds": " The deduction is larger than what is left to transfer, so that amount is 0.00.",
        "bank_transfer_made": "Bank transfer made",
        "bank_remaining": "Remaining to pay by bank transfer",
        "no_reference": "No reference",
        "bank": "Bank",
        "bank_code": "Bank code",
        "branch": "Branch",
        "account": "Account",
        "account_holder": "Account holder",
        "no_bank": "No bank account on file.",
        "other_payees_heading": "Transfers to other payees",
        "payee": "Payee",
        "amount_to_transfer_ils": "Amount to transfer (ILS)",
        "other_payees_note": "Each amount is what is still left to pay that payee by bank transfer.",
        "payment_details": "Payment details (ILS)",
        "payment_details_note": (
            "Shaded component totals summarize the individual demands below them. "
            "They are not additional payments."
        ),
        "component_unit": "Component / payment unit",
        "component": "Component",
        "amount": "Amount",
        "method": "Method",
        "reference": "Reference",
        "cash_date": "Cash date",
        "paid_at": "Paid at (UTC)",
        "employee_share": "Employee share",
        "audit_heading": "Calculation and payment audit",
        "units": "Units",
        "required_minimum": "Required minimum",
        "unit_rate": "Unit rate",
        "employee_deduction": "Employee deduction",
        "transfer_reference": "Transfer/check reference",
        "cash_reference": "Cash reference",
        "payment_status": "Payment status",
        "derived": " (derived)",
        "period_detail": "Period detail",
        "weekly_dates": "Weekly demand dates:",
        "none": "None",
        "eligible_shabbat": "Eligible Shabbat",
        "selected": "Selected",
        "stored_rate": "Stored rate (ILS)",
        "yes": "Yes",
        "no": "No",
        "selected_shabbatot": "Selected Shabbatot:",
        "required_units": "Required units:",
        "billed_units": "Billed units:",
        "validation": "Validation",
        "can_close": "Can close:",
        "no_blockers": "No validation blockers.",
        "sheet_record": "Sheet record",
        "employee_id": "Employee ID",
        "sheet_id": "Sheet ID",
        "created_at": "Created at (UTC)",
        "updated_at": "Updated at (UTC)",
        "closed_at": "Closed at (UTC)",
        "bank_accounts": "Bank accounts",
        "component_total": "Component total",
        "contract_minimum_adjustment": "Contract minimum adjustment",
        "week_starting": "Week starting",
        "shabbat_day": "Shabbat",
        "monthly_payment": "Monthly payment",
        "per_demand": "Per demand",
        "employee_title": "Employee payment report",
        "internal_title": "Internal payment report",
        "payslip_title": "Like a payslip",
        "courtesy": (
            "This is a courtesy summary of the monthly payment sheet, laid out like a payslip. "
            "It is not a statutory Israeli pay slip."
        ),
        "earnings": "Earnings (ILS)",
        "quantity": "Quantity",
        "gross_pay": "Gross pay",
        "no_earnings": "No earnings on this sheet.",
        "deductions": "Deductions (ILS)",
        "employee_share_suffix": "employee share",
        "no_deductions": "No deductions on this sheet.",
        "total_deductions": "Total deductions",
        "net_pay": "Net pay",
        "net_note": "Net pay is gross pay minus the employee deductions above.",
        "payment_to_employee": "Payment to the employee",
        "bank_transfer_amount": "Bank transfer amount",
        "payslip_transfer_note": (
            "Cash and check show what is required, what was paid, and what is left. "
            "Each completed bank transfer is listed with its reference. "
            "The last line is what is still left to pay by bank transfer."
        ),
        "employer_remittances": "Employer remittances (information only)",
        "amount_ils": "Amount (ILS)",
        "employer_note": (
            "These amounts are paid by the employer on your behalf. They are not part of your net pay."
        ),
        "shabbat_one": (
            "{count} Shabbat was selected. The contract minimum is {minimum}, prorated to {required} "
            "because this period covers {days} of {dim} days. The shortfall is not charged."
        ),
        "shabbat_many": (
            "{count} Shabbatot were selected. The contract minimum is {minimum}, prorated to {required} "
            "because this period covers {days} of {dim} days. The shortfall is not charged."
        ),
    },
    "he": {
        "print": "הדפסה / שמירה כ-PDF",
        "print_hint_report": "השתמשו בחלון ההדפסה של הדפדפן כדי להדפיס או לשמור את הדוח כ-PDF.",
        "print_hint_payslip": "השתמשו בחלון ההדפסה של הדפדפן כדי להדפיס או לשמור את הסיכום הזה כ-PDF.",
        "language": "שפה",
        "period": "תקופה",
        "status": "סטטוס",
        "work_start_date": "תאריך תחילת עבודה",
        "obligated_days": "ימי חובה",
        "of": "מתוך",
        "overdue": "גיליון התשלום הזה באיחור.",
        "totals_by_payee": "סיכום לפי מוטב (ש\"ח)",
        "payee_method": "מוטב / אמצעי תשלום",
        "to_pay": "לתשלום",
        "paid": "שולם",
        "remaining": "יתרה",
        "required": "נדרש",
        "not_selected": "לא נבחר",
        "employee_deductions": "ניכויי עובד (התאמה לשכר הנטו)",
        "net_of_insurance": "הסכום לעובד הוא נטו אחרי ניכויי ביטוח. סכומי התשלום נשארים ברוטו. הניכויים הם התאמה, לא תשלום נפרד.",
        "bank_transfer_heading": "העברה בנקאית לעובד",
        "amount_to_transfer": "סכום להעברה",
        "ils": "ש\"ח",
        "transfer_note": "במזומן ובצ'ק מופיעים הסכום הנדרש, הסכום ששולם, והיתרה אם נותרה. כל העברה בנקאית שבוצעה מופיעה עם האסמכתא שלה. השורה האחרונה היא הסכום שנותר לשלם בהעברה בנקאית.",
        "transfer_exceeds": " הניכוי גדול ממה שנותר להעברה, לכן הסכום הוא 0.00.",
        "bank_transfer_made": "העברה בנקאית שבוצעה",
        "bank_remaining": "נותר לתשלום בהעברה בנקאית",
        "no_reference": "ללא אסמכתא",
        "bank": "בנק",
        "bank_code": "קוד בנק",
        "branch": "סניף",
        "account": "חשבון",
        "account_holder": "בעל החשבון",
        "no_bank": "אין חשבון בנק שמור.",
        "other_payees_heading": "העברות למוטבים אחרים",
        "payee": "מוטב",
        "amount_to_transfer_ils": "סכום להעברה (ש\"ח)",
        "other_payees_note": "כל סכום הוא מה שנותר לשלם לאותו מוטב בהעברה בנקאית.",
        "payment_details": "פירוט תשלום (ש\"ח)",
        "payment_details_note": "שורות הרכיב המודגשות מסכמות את הדרישות שמתחתיהן. הן אינן תשלום נוסף.",
        "component_unit": "רכיב / יחידת תשלום",
        "component": "רכיב",
        "amount": "סכום",
        "method": "אמצעי",
        "reference": "אסמכתא",
        "cash_date": "תאריך מזומן",
        "paid_at": "שולם בתאריך (UTC)",
        "employee_share": "חלק העובד",
        "audit_heading": "ביקורת חישוב ותשלום",
        "units": "יחידות",
        "required_minimum": "מינימום נדרש",
        "unit_rate": "תעריף ליחידה",
        "employee_deduction": "ניכוי עובד",
        "transfer_reference": "אסמכתת העברה/צ'ק",
        "cash_reference": "אסמכתת מזומן",
        "payment_status": "סטטוס תשלום",
        "derived": " (נגזר)",
        "period_detail": "פירוט התקופה",
        "weekly_dates": "תאריכי דרישה שבועית:",
        "none": "אין",
        "eligible_shabbat": "שבת זכאית",
        "selected": "נבחר",
        "stored_rate": "תעריף שמור (ש\"ח)",
        "yes": "כן",
        "no": "לא",
        "selected_shabbatot": "שבתות שנבחרו:",
        "required_units": "יחידות נדרשות:",
        "billed_units": "יחידות לחיוב:",
        "validation": "אימות",
        "can_close": "אפשר לסגור:",
        "no_blockers": "אין חסמי אימות.",
        "sheet_record": "רשומת הגיליון",
        "employee_id": "מזהה עובד",
        "sheet_id": "מזהה גיליון",
        "created_at": "נוצר בתאריך (UTC)",
        "updated_at": "עודכן בתאריך (UTC)",
        "closed_at": "נסגר בתאריך (UTC)",
        "bank_accounts": "חשבונות בנק",
        "component_total": "סה\"כ רכיב",
        "contract_minimum_adjustment": "השלמה למינימום החוזי",
        "week_starting": "שבוע שמתחיל",
        "shabbat_day": "שבת",
        "monthly_payment": "תשלום חודשי",
        "per_demand": "לפי דרישה",
        "employee_title": "דוח תשלום לעובד",
        "internal_title": "דוח תשלום פנימי",
        "payslip_title": "כמו תלוש",
        "courtesy": "זהו סיכום נוחות של גיליון התשלום החודשי, במבנה של תלוש. הוא אינו תלוש שכר רשמי.",
        "earnings": "שכר (ש\"ח)",
        "quantity": "כמות",
        "gross_pay": "שכר ברוטו",
        "no_earnings": "אין רכיבי שכר בגיליון הזה.",
        "deductions": "ניכויים (ש\"ח)",
        "employee_share_suffix": "חלק העובד",
        "no_deductions": "אין ניכויים בגיליון הזה.",
        "total_deductions": "סה\"כ ניכויים",
        "net_pay": "שכר נטו",
        "net_note": "השכר הנטו הוא הברוטו פחות ניכויי העובד שלמעלה.",
        "payment_to_employee": "תשלום לעובד",
        "bank_transfer_amount": "סכום העברה בנקאית",
        "payslip_transfer_note": "במזומן ובצ'ק מופיעים הסכום הנדרש, הסכום ששולם, והיתרה אם נותרה. כל העברה בנקאית שבוצעה מופיעה עם האסמכתא שלה. השורה האחרונה היא הסכום שנותר לשלם בהעברה בנקאית.",
        "employer_remittances": "העברות המעסיק (לידיעה בלבד)",
        "amount_ils": "סכום (ש\"ח)",
        "employer_note": "הסכומים האלה משולמים על ידי המעסיק עבורכם. הם אינם חלק מהשכר הנטו.",
        "shabbat_one": "נבחרה שבת אחת. המינימום בחוזה הוא {minimum}, ולאחר חישוב יחסי הוא {required} כי התקופה מכסה {days} מתוך {dim} ימים. החוסר לא מחויב.",
        "shabbat_many": "נבחרו {count} שבתות. המינימום בחוזה הוא {minimum}, ולאחר חישוב יחסי הוא {required} כי התקופה מכסה {days} מתוך {dim} ימים. החוסר לא מחויב.",
    },
    "hi": {
        "print": "प्रिंट / PDF के रूप में सहेजें",
        "print_hint_report": "इस रिपोर्ट को प्रिंट करने या PDF के रूप में सहेजने के लिए ब्राउज़र का प्रिंट संवाद उपयोग करें.",
        "print_hint_payslip": "इस सार को प्रिंट करने या PDF के रूप में सहेजने के लिए ब्राउज़र का प्रिंट संवाद उपयोग करें.",
        "language": "भाषा",
        "period": "अवधि",
        "status": "स्थिति",
        "work_start_date": "काम शुरू होने की तारीख",
        "obligated_days": "अनिवार्य दिन",
        "of": "में से",
        "overdue": "यह भुगतान पत्र अतिदेय है.",
        "totals_by_payee": "प्राप्तकर्ता के अनुसार योग (ILS)",
        "payee_method": "प्राप्तकर्ता / भुगतान तरीका",
        "to_pay": "देय",
        "paid": "भुगतान किया",
        "remaining": "शेष",
        "required": "आवश्यक",
        "not_selected": "चयनित नहीं",
        "employee_deductions": "कर्मचारी कटौतियां (शुद्ध वेतन का समायोजन)",
        "net_of_insurance": "कर्मचारी का योग बीमा कटौती के बाद का शुद्ध योग है. भुगतान राशियां सकल रहती हैं. कटौतियां समायोजन हैं, अलग भुगतान नहीं.",
        "bank_transfer_heading": "कर्मचारी को बैंक ट्रांसफर",
        "amount_to_transfer": "ट्रांसफर की राशि",
        "ils": "ILS",
        "transfer_note": "नकद और चेक में आवश्यक राशि, चुकाई गई राशि, और शेष राशि दिखती है. हर पूरा बैंक ट्रांसफर अपने संदर्भ के साथ अलग पंक्ति में है. आखिरी पंक्ति वह राशि है जो बैंक ट्रांसफर से अभी बाकी है.",
        "transfer_exceeds": " कटौती शेष ट्रांसफर से बड़ी है, इसलिए वह राशि 0.00 है.",
        "bank_transfer_made": "किया गया बैंक ट्रांसफर",
        "bank_remaining": "बैंक ट्रांसफर में शेष भुगतान",
        "no_reference": "कोई संदर्भ नहीं",
        "bank": "बैंक",
        "bank_code": "बैंक कोड",
        "branch": "शाखा",
        "account": "खाता",
        "account_holder": "खाताधारक",
        "no_bank": "कोई बैंक खाता दर्ज नहीं है.",
        "other_payees_heading": "अन्य प्राप्तकर्ताओं को ट्रांसफर",
        "payee": "प्राप्तकर्ता",
        "amount_to_transfer_ils": "ट्रांसफर की राशि (ILS)",
        "other_payees_note": "प्रत्येक राशि वह बैंक ट्रांसफर है जो उस प्राप्तकर्ता को अभी बाकी है.",
        "payment_details": "भुगतान विवरण (ILS)",
        "payment_details_note": "छायांकित घटक योग नीचे की अलग मांगों का सार हैं. वे अतिरिक्त भुगतान नहीं हैं.",
        "component_unit": "घटक / भुगतान इकाई",
        "component": "घटक",
        "amount": "राशि",
        "method": "तरीका",
        "reference": "संदर्भ",
        "cash_date": "नकद तारीख",
        "paid_at": "भुगतान समय (UTC)",
        "employee_share": "कर्मचारी का हिस्सा",
        "audit_heading": "गणना और भुगतान ऑडिट",
        "units": "इकाइयां",
        "required_minimum": "आवश्यक न्यूनतम",
        "unit_rate": "इकाई दर",
        "employee_deduction": "कर्मचारी कटौती",
        "transfer_reference": "ट्रांसफर/चेक संदर्भ",
        "cash_reference": "नकद संदर्भ",
        "payment_status": "भुगतान स्थिति",
        "derived": " (व्युत्पन्न)",
        "period_detail": "अवधि विवरण",
        "weekly_dates": "साप्ताहिक मांग तिथियां:",
        "none": "कोई नहीं",
        "eligible_shabbat": "योग्य शब्बत",
        "selected": "चयनित",
        "stored_rate": "सहेजी दर (ILS)",
        "yes": "हां",
        "no": "नहीं",
        "selected_shabbatot": "चयनित शब्बत:",
        "required_units": "आवश्यक इकाइयां:",
        "billed_units": "बिल की इकाइयां:",
        "validation": "सत्यापन",
        "can_close": "बंद कर सकते हैं:",
        "no_blockers": "कोई सत्यापन अवरोध नहीं.",
        "sheet_record": "पत्र रिकॉर्ड",
        "employee_id": "कर्मचारी आईडी",
        "sheet_id": "पत्र आईडी",
        "created_at": "बनने का समय (UTC)",
        "updated_at": "अपडेट का समय (UTC)",
        "closed_at": "बंद होने का समय (UTC)",
        "bank_accounts": "बैंक खाते",
        "component_total": "घटक कुल",
        "contract_minimum_adjustment": "अनुबंध न्यूनतम समायोजन",
        "week_starting": "सप्ताह की शुरुआत",
        "shabbat_day": "शब्बत",
        "monthly_payment": "मासिक भुगतान",
        "per_demand": "प्रति मांग",
        "employee_title": "कर्मचारी भुगतान रिपोर्ट",
        "internal_title": "आंतरिक भुगतान रिपोर्ट",
        "payslip_title": "पेस्लिप जैसा",
        "courtesy": "यह मासिक भुगतान पत्र का एक सौजन्य सार है, पेस्लिप की तरह. यह वैधानिक इजरायली पेस्लिप नहीं है.",
        "earnings": "कमाई (ILS)",
        "quantity": "मात्रा",
        "gross_pay": "सकल वेतन",
        "no_earnings": "इस पत्र में कोई कमाई नहीं है.",
        "deductions": "कटौतियां (ILS)",
        "employee_share_suffix": "कर्मचारी का हिस्सा",
        "no_deductions": "इस पत्र में कोई कटौती नहीं है.",
        "total_deductions": "कुल कटौतियां",
        "net_pay": "शुद्ध वेतन",
        "net_note": "शुद्ध वेतन सकल वेतन में से ऊपर की कर्मचारी कटौतियां घटाकर है.",
        "payment_to_employee": "कर्मचारी को भुगतान",
        "bank_transfer_amount": "बैंक ट्रांसफर राशि",
        "payslip_transfer_note": "नकद और चेक में आवश्यक राशि, चुकाई गई राशि, और शेष राशि दिखती है. हर पूरा बैंक ट्रांसफर अपने संदर्भ के साथ अलग पंक्ति में है. आखिरी पंक्ति वह राशि है जो बैंक ट्रांसफर से अभी बाकी है.",
        "employer_remittances": "नियोक्ता प्रेषण (केवल जानकारी)",
        "amount_ils": "राशि (ILS)",
        "employer_note": "ये राशियां नियोक्ता आपकी ओर से चुकाता है. ये आपके शुद्ध वेतन का हिस्सा नहीं हैं.",
        "shabbat_one": "{count} शब्बत चुना गया. अनुबंध न्यूनतम {minimum} है, जो {required} तक आनुपातिक है क्योंकि यह अवधि {dim} में से {days} दिन कवर करती है. कमी का शुल्क नहीं लिया जाता.",
        "shabbat_many": "{count} शब्बत चुने गए. अनुबंध न्यूनतम {minimum} है, जो {required} तक आनुपातिक है क्योंकि यह अवधि {dim} में से {days} दिन कवर करती है. कमी का शुल्क नहीं लिया जाता.",
    },
}


def resolve(value: str | None) -> str:
    return value if value in LOCALES else "en"


def labels(locale: str) -> dict[str, str]:
    return TEXT[resolve(locale)]


def payee_labels(locale: str) -> dict[str, str]:
    return PAYEES[resolve(locale)]


def method_labels(locale: str) -> dict[str, str]:
    return METHODS[resolve(locale)]


def component_name(key: str, stored: str, locale: str) -> str:
    return COMPONENTS[resolve(locale)].get(key, stored)


def _unit(row: dict, locale: str) -> str:
    text = TEXT[locale]
    if row["is_summary"]:
        return text["component_total"]
    if row.get("demand_kind") == "minimum":
        return text["contract_minimum_adjustment"]
    if row.get("demand_date"):
        prefix = text["week_starting"] if row.get("demand_kind") == "weekly" else text["shabbat_day"]
        return f"{prefix} {row['demand_date']}"
    return text["monthly_payment"]


def _shabbat_note(report: dict, locale: str) -> str | None:
    billing = report.get("shabbat_billing") or {}
    if not billing.get("needs_explanation"):
        return None
    selected = int(billing.get("selected_count") or 0)
    template = TEXT[locale]["shabbat_one" if selected == 1 else "shabbat_many"]
    return template.format(
        count=selected,
        minimum=billing.get("contract_minimum"),
        required=billing.get("required_units"),
        days=report.get("obligated_days"),
        dim=report.get("days_in_month"),
    )


def localize_report(report: dict, locale: str) -> dict:
    locale = resolve(locale)
    if locale == "en":
        return report
    data = copy.deepcopy(report)
    text = TEXT[locale]
    data["title"] = text["internal_title"] if data.get("internal") else text["employee_title"]
    data["sheet_status"] = STATUSES[locale].get(data.get("status_code"), data["sheet_status"])
    for row in data["rows"]:
        row["name"] = component_name(row.get("component_key"), row["name"], locale)
        row["unit"] = _unit(row, locale)
        row["payee"] = PAYEES[locale].get(row.get("payee_code"), row["payee"])
        row["status"] = ROW_STATUS[locale].get(row.get("status_code"), row["status"])
        if row["is_summary"]:
            row["method"] = text["per_demand"]
        else:
            row["method"] = METHODS[locale].get(row.get("method_code"), text["not_selected"])
    note = _shabbat_note(data, locale)
    if note and data.get("shabbat_billing"):
        data["shabbat_billing"]["explanation"] = note
    audit = data.get("audit")
    if audit:
        by_id = {row["id"]: row for row in data["rows"]}
        for blocker in audit["blockers"]:
            row = by_id.get(blocker.get("line_id"))
            if row:
                blocker["line"] = f"{row['name']} - {row['unit']}"
            blocker["reason"] = BLOCKERS[locale].get(blocker.get("reason_code"), blocker["reason"])
    return data


def localize_payslip(report: dict, locale: str) -> dict:
    locale = resolve(locale)
    if locale == "en":
        return report
    data = copy.deepcopy(report)
    data["title"] = TEXT[locale]["payslip_title"]
    data["sheet_status"] = STATUSES[locale].get(data.get("status_code"), data["sheet_status"])
    for item in data["earnings"]:
        item["name"] = component_name(item.get("component_key"), item["name"], locale)
    for item in data["deductions"]:
        item["name"] = component_name(item.get("component_key"), item["name"], locale)
    return data
