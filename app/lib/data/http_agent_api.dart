import 'dart:convert';

import 'package:http/http.dart' as http;

import 'agent_api.dart';
import 'events.dart';
import 'models.dart';

/// The real agent. In a browser `http` uses fetch, so lines arrive as sent.
class HttpAgentApi implements AgentApi {
  HttpAgentApi(this.baseUrl, {http.Client? client})
    : _client = client ?? http.Client();

  final String baseUrl;
  final http.Client _client;

  @override
  Stream<AgentEvent> send(AgentRequest request) async* {
    final post = http.Request('POST', Uri.parse('$baseUrl/agent'))
      ..headers['Content-Type'] = 'application/json'
      ..body = jsonEncode(request.toJson());
    final http.StreamedResponse response;
    try {
      response = await _client.send(post);
    } on Exception {
      throw const AgentFailure(AgentFailureKind.offline);
    }
    if (response.statusCode != 200) throw await _failure(response);
    yield* readEvents(response.stream, language: request.language);
  }

  Future<AgentFailure> _failure(http.StreamedResponse response) async {
    Object? detail;
    try {
      final body = jsonDecode(await response.stream.bytesToString());
      detail = (body as Json)['detail'];
    } catch (_) {
      // Not the API's own error body; the status is enough.
    }
    if (response.statusCode == 429) {
      final seconds = detail is Json ? detail['retry_after_s'] : null;
      return AgentFailure(
        AgentFailureKind.rateLimited,
        retryAfter: seconds is num ? Duration(seconds: seconds.ceil()) : null,
      );
    }
    return AgentFailure(
      response.statusCode == 403 && detail == 'consent_required'
          ? AgentFailureKind.consentRequired
          : AgentFailureKind.server,
    );
  }
}
