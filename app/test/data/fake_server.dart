// The case-file and attachment routes of the API contract, in memory.
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

class FakeServer {
  static const url = 'http://server.test/api/v1';

  final versions = <String, int>{};
  final cases = <String, Map<String, dynamic>>{};
  final uploads = <String, List<int>>{};
  final confirmed = <String>{};

  /// Attachment rows not deleted. Confirmed or not, each counts towards the
  /// case's size limit.
  final rows = <String>{};
  int created = 0;

  /// Every request fails to connect.
  bool offline = false;

  /// The file storage refuses the bytes of a photo.
  bool refuseUploads = false;
  bool refuseConfirm = false;
  bool refuseDelete = false;

  late final client = MockClient(_handle);

  void seed(Map<String, dynamic> file, {int version = 1}) {
    final id = file['case_id'] as String;
    cases[id] = file;
    versions[id] = version;
  }

  Future<http.Response> _handle(http.Request request) async {
    if (offline) throw http.ClientException('offline');
    final path = request.url.path;
    if (request.url.host == 'files.test') {
      if (refuseUploads) return http.Response('', 500);
      uploads[request.url.pathSegments.last] = request.bodyBytes;
      return http.Response('', 200);
    }
    if (request.headers['Authorization'] != 'Bearer test-token') {
      return _json({'detail': 'Invalid token'}, 401);
    }
    final parts = path.replaceFirst('/api/v1/', '').split('/');
    if (parts.first == 'case-files') {
      if (parts.length == 1) {
        return _json({
          'case_files': [
            for (final id in cases.keys)
              {
                'case_id': id,
                'title': cases[id]!['title'],
                'version': versions[id],
                'updated_at': '2026-12-31T10:00:00+05:30',
              },
          ],
        });
      }
      final id = parts[1];
      if (request.method == 'GET') {
        return cases.containsKey(id)
            ? _json({'version': versions[id], 'case': cases[id]})
            : _json({'detail': 'Case not found'}, 404);
      }
      final body = _body(request);
      final current = versions[id] ?? 0;
      if (body['base_version'] != current) {
        return _json({
          'detail': {'code': 'version_conflict', 'version': current},
        }, 409);
      }
      seed(body['case'] as Map<String, dynamic>, version: current + 1);
      return _json({'version': current + 1});
    }
    // /cases/{case_id}/attachments/...
    if (!cases.containsKey(parts[1])) {
      return _json({'detail': 'Case not found'}, 404);
    }
    if (request.method == 'DELETE') {
      if (refuseDelete) return http.Response('', 500);
      rows.remove(parts[3]);
      return http.Response('', 204);
    }
    if (parts[3] == 'upload-url') {
      final id = 'attachment-${++created}';
      rows.add(id);
      return _json({
        'attachment_id': id,
        'upload_url': 'http://files.test/$id',
      });
    }
    final id = _body(request)['attachment_id'] as String;
    if (refuseConfirm) return http.Response('', 500);
    if (!uploads.containsKey(id)) return _json({'detail': 'Not found'}, 400);
    confirmed.add(id);
    return _json({'attachment_id': id});
  }

  Map<String, dynamic> _body(http.Request request) =>
      jsonDecode(utf8.decode(request.bodyBytes)) as Map<String, dynamic>;

  http.Response _json(Object body, [int status = 200]) => http.Response.bytes(
    utf8.encode(jsonEncode(body)),
    status,
    headers: {'content-type': 'application/json'},
  );
}
