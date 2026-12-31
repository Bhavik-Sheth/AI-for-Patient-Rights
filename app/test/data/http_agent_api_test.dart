import 'dart:convert';

import 'package:arogyaone/data/agent_api.dart';
import 'package:arogyaone/data/events.dart';
import 'package:arogyaone/data/http_agent_api.dart';
import 'package:arogyaone/data/models.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const request = AgentRequest(language: 'en', consent: true, message: 'Help');

HttpAgentApi api(int status, String body) => HttpAgentApi(
  'http://localhost:8000/api/v1',
  client: MockClient.streaming(
    (_, _) async =>
        http.StreamedResponse(Stream.value(utf8.encode(body)), status),
  ),
);

Future<AgentFailure> failureOf(HttpAgentApi api) async {
  try {
    await api.send(request).toList();
  } on AgentFailure catch (failure) {
    return failure;
  }
  fail('no failure');
}

void main() {
  test('posts the request to /agent and reads the lines', () async {
    late http.BaseRequest sent;
    late String body;
    final client = MockClient.streaming((r, stream) async {
      sent = r;
      body = await stream.bytesToString();
      return http.StreamedResponse(
        Stream.value(utf8.encode('{"type":"done","reason":"complete"}\n')),
        200,
      );
    });
    final events = await HttpAgentApi(
      'http://localhost:8000/api/v1',
      client: client,
    ).send(request).toList();
    expect(events.single, isA<DoneEvent>());
    expect(sent.method, 'POST');
    expect(sent.url.toString(), 'http://localhost:8000/api/v1/agent');
    expect(sent.headers['content-type'], startsWith('application/json'));
    expect(jsonDecode(body), request.toJson());
    expect(const Facts().toJson(), jsonDecode(body)['case']['facts']);
  });

  for (final (status, body, kind) in [
    (401, '{"detail":"Invalid token"}', AgentFailureKind.server),
    (403, '{"detail":"consent_required"}', AgentFailureKind.consentRequired),
    (403, '<html>blocked</html>', AgentFailureKind.server),
    (413, '{"detail":"too_large"}', AgentFailureKind.server),
    (422, '{"detail":[]}', AgentFailureKind.server),
    (500, 'Internal Server Error', AgentFailureKind.server),
    (429, 'slow down', AgentFailureKind.rateLimited),
  ]) {
    test('status $status "$body" is ${kind.name}', () async {
      expect((await failureOf(api(status, body))).kind, kind);
    });
  }

  test('429 says how long to wait', () async {
    final failure = await failureOf(
      api(429, '{"detail":{"code":"rate_limited","retry_after_s":30}}'),
    );
    expect(failure.kind, AgentFailureKind.rateLimited);
    expect(failure.retryAfter, const Duration(seconds: 30));
  });

  test('no connection is offline', () async {
    final failure = await failureOf(
      HttpAgentApi(
        'http://localhost:8000/api/v1',
        client: MockClient.streaming(
          (_, _) async => throw http.ClientException('refused'),
        ),
      ),
    );
    expect(failure.kind, AgentFailureKind.offline);
  });

  test('the fake is the default', () {
    expect(createAgentApi().runtimeType.toString(), 'FakeAgentApi');
  });
}
