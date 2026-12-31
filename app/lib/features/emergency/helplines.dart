/// A number or website to reach for help. [id] is one of the API contract's
/// `helpline_ids`.
class Helpline {
  const Helpline({
    required this.id,
    required this.name,
    required this.number,
    required this.note,
    required this.sourceUrl,
    required this.checkedOn,
  });

  final String id;
  final String name;

  /// Null when only the website is listed.
  final String? number;
  final String note;

  /// The official page the entry was checked against.
  final String sourceUrl;

  /// The day it was checked, as `yyyy-MM-dd`.
  final String checkedOn;
}

/// In the order shown. Kept in code so it is there with no network.
const helplines = [
  Helpline(
    id: 'emergency',
    name: 'Emergency',
    number: '112',
    note: 'Police, fire and medical emergencies',
    sourceUrl: 'https://112.gov.in/features',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'ambulance',
    name: 'Ambulance',
    number: '108',
    note: 'Calls an ambulance',
    sourceUrl:
        'https://nhm.gov.in/index1.php?lang=1&level=2&sublinkid=1217&lid=189',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'charity_beds',
    name: 'Charity hospital help desk',
    number: '1800 123 2211',
    note: 'Maharashtra: beds at charity hospitals',
    sourceUrl: 'https://charitymedicalhelpdesk.maharashtra.gov.in/Home/AboutUs',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'pmjay',
    name: 'Ayushman Bharat PM-JAY',
    number: '14555',
    note: 'Call centre for the PM-JAY health scheme',
    sourceUrl: 'https://cgrms.nha.gov.in/FAQBeneficiary.pdf',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'consumer',
    name: 'National Consumer Helpline',
    number: null,
    note: 'Consumer complaints',
    sourceUrl: 'https://consumerhelpline.gov.in/',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'insurance',
    name: 'Bima Bharosa (IRDAI)',
    number: null,
    note: 'Insurance complaints',
    sourceUrl: 'https://bimabharosa.irdai.gov.in/',
    checkedOn: '2026-12-31',
  ),
];
