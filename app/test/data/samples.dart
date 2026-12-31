// Made-up data shared by the data tests.
const source = {
  'chunk_id': 'k1',
  'title': 'Sample source',
  'section': '1',
  'url': 'https://example.org/sample-source',
  'checked_on': '2026-12-31',
};

Map<String, dynamic> text(String en) => {'en': en, 'hi': null};

Map<String, dynamic> claim(String id, [String en = 'A sample right']) => {
  'id': id,
  'kind': 'right',
  'text': text(en),
  'quote': 'SAMPLE TEXT, not the official wording: a made-up rule.',
  'hours': null,
  'source': source,
};

Map<String, dynamic> card(String id, List<String> claimIds) => {
  'id': id,
  'title': text('Card'),
  'lines': [text('Line')],
  'claim_ids': claimIds,
  'quote': 'SAMPLE TEXT, not the official wording: a made-up rule.',
  'source': source,
};

Map<String, dynamic> draft(String id, List<String> claimIds) => {
  'id': id,
  'to': 'Sample Hospital',
  'subject': 'Subject',
  'body': 'Body [blank]',
  'claim_ids': claimIds,
};

Map<String, dynamic> action(
  String id,
  String type,
  Map<String, dynamic> payload,
) => {'id': id, 'type': type, 'label': text('Do it'), 'payload': payload};
