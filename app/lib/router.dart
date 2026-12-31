import 'package:go_router/go_router.dart';

import 'features/account/account_screen.dart';
import 'features/case/case_screen.dart';
import 'features/desk_card/desk_card_screen.dart';
import 'features/draft/draft_screen.dart';
import 'features/emergency/emergency_screen.dart';
import 'features/help/help_screen.dart';
import 'features/home/home_screen.dart';
import 'features/insurance/insurance_screen.dart';
import 'features/intake/intake_screen.dart';
import 'features/ladder/ladder_screen.dart';
import 'features/situation/situation_screen.dart';

GoRouter createRouter({String? initialLocation}) {
  return GoRouter(
    initialLocation: initialLocation,
    routes: [
      GoRoute(path: '/', builder: (_, _) => const HomeScreen()),
      GoRoute(path: '/case', builder: (_, _) => const CaseScreen()),
      GoRoute(path: '/help', builder: (_, _) => const HelpScreen()),
      GoRoute(path: '/insurance', builder: (_, _) => const InsuranceScreen()),
      GoRoute(path: '/emergency', builder: (_, _) => const EmergencyScreen()),
      GoRoute(path: '/intake', builder: (_, _) => const IntakeScreen()),
      GoRoute(path: '/situation', builder: (_, _) => const SituationScreen()),
      GoRoute(
        path: '/desk-card/:id',
        builder: (_, state) => DeskCardScreen(id: state.pathParameters['id']!),
      ),
      GoRoute(
        path: '/draft/:id',
        builder: (_, state) => DraftScreen(id: state.pathParameters['id']!),
      ),
      GoRoute(path: '/ladder', builder: (_, _) => const LadderScreen()),
      GoRoute(path: '/account', builder: (_, _) => const AccountScreen()),
    ],
  );
}
