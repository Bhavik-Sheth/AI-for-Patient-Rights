/// A number or website to reach for help. [id] is one of the API contract's
/// `helpline_ids`. Its name and note are in the ARB files, under that ID.
class Helpline {
  const Helpline({
    required this.id,
    required this.number,
    required this.sourceUrl,
    required this.checkedOn,
  });

  final String id;

  /// Null when only the website is listed.
  final String? number;

  /// The official page the entry was checked against.
  final String sourceUrl;

  /// The day it was checked, as `yyyy-MM-dd`.
  final String checkedOn;
}

/// In the order shown. Kept in code so it is there with no network.
const helplines = [
  Helpline(
    id: 'emergency',
    number: '112',
    sourceUrl: 'https://112.gov.in/features',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'ambulance',
    number: '108',
    sourceUrl:
        'https://nhm.gov.in/index1.php?lang=1&level=2&sublinkid=1217&lid=189',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'charity_beds',
    number: '1800 123 2211',
    sourceUrl: 'https://charitymedicalhelpdesk.maharashtra.gov.in/Home/AboutUs',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'pmjay',
    number: '14555',
    sourceUrl: 'https://cgrms.nha.gov.in/FAQBeneficiary.pdf',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'consumer',
    number: null,
    sourceUrl: 'https://consumerhelpline.gov.in/',
    checkedOn: '2026-12-31',
  ),
  Helpline(
    id: 'insurance',
    number: null,
    sourceUrl: 'https://bimabharosa.irdai.gov.in/',
    checkedOn: '2026-12-31',
  ),
];
