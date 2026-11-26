/// TONE3000 browse bottom sheet — opened from NAM segment's BROWSE button.
///
/// Auth states:
///   Not authenticated   → "Sign in" card; tapping launches PKCE OAuth via
///                         [Tone3000AuthNotifier.signIn].
///   Authenticating      → spinner overlay on the sign-in card.
///   Authenticated       → search bar + filter chips + catalog results.
///
/// Auth state is sourced from [tone3000SessionProvider] (backed by
/// [tone3000AuthProvider] since Stage 0).
library;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/models/nam_capture.dart';
import '../../core/state/nam_library_state.dart';
import '../../core/state/tone3000_session.dart' show tone3000AuthProvider;
import '../../core/theme/boss_theme.dart';
import '../../widgets/boss_action_button.dart';
import '../../widgets/boss_module.dart';

// ─────────────────────────────────────────────────────────────────────────────
//  Browse filter enum  (chip row)
// ─────────────────────────────────────────────────────────────────────────────

enum _BrowseFilter {
  all('ALL'),
  amps('AMPS'),
  cabs('CABS'),
  fullChain('FULL CHAIN'),
  effects('EFFECTS');

  const _BrowseFilter(this.label);
  final String label;
}

// ─────────────────────────────────────────────────────────────────────────────
//  Bottom sheet widget
// ─────────────────────────────────────────────────────────────────────────────

class Tone3000BrowseSheet extends ConsumerStatefulWidget {
  const Tone3000BrowseSheet({super.key});

  @override
  ConsumerState<Tone3000BrowseSheet> createState() =>
      _Tone3000BrowseSheetState();
}

class _Tone3000BrowseSheetState extends ConsumerState<Tone3000BrowseSheet> {
  final _searchCtrl = TextEditingController();
  _BrowseFilter _filter = _BrowseFilter.all;

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  void _search() {
    // Map browse filter → NamGearType (null = all)
    final NamGearType? gearType = switch (_filter) {
      _BrowseFilter.all => null,
      _BrowseFilter.amps => NamGearType.amp,
      _BrowseFilter.cabs => NamGearType.cab,
      _BrowseFilter.fullChain => NamGearType.ampCab,
      // For 'effects', pass null and do client-side filter below.
      _BrowseFilter.effects => null,
    };
    ref.read(namLibraryProvider.notifier).browseTone3000(
          _searchCtrl.text.trim(),
          gearType,
          1,
        );
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(tone3000SessionProvider);
    final isAuthenticated = session.status.isAuthenticated;
    final state = ref.watch(namLibraryProvider);

    return DraggableScrollableSheet(
      initialChildSize: 0.85,
      minChildSize: 0.50,
      maxChildSize: 0.95,
      expand: false,
      builder: (ctx, scrollCtrl) => Column(
        children: [
          // ── Drag handle ──
          Padding(
            padding: const EdgeInsets.only(top: 10, bottom: 4),
            child: Container(
              width: 36,
              height: 4,
              decoration: BoxDecoration(
                color: BossColors.textDim,
                borderRadius: BorderRadius.circular(2),
              ),
            ),
          ),

          // ── Header row ──
          _buildHeader(context),

          // ── Search + filter (authenticated only) ──
          if (isAuthenticated) ...[
            _buildSearchBar(),
            const SizedBox(height: 4),
            _buildFilterRow(),
            const SizedBox(height: 4),
          ],

          // ── Content area ──
          Expanded(
            child: isAuthenticated
                ? _buildResults(state, scrollCtrl)
                : _buildNotConnected(context),
          ),
        ],
      ),
    );
  }

  // ── Header ───────────────────────────────────────────────────────────────

  Widget _buildHeader(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 2, 8, 8),
      child: Row(
        children: [
          const Text(
            'BROWSE TONE3000',
            style: TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.4,
              color: BossColors.textPrimary,
            ),
          ),
          const Spacer(),
          IconButton(
            icon: const Icon(Icons.close,
                size: 18, color: BossColors.textDim),
            onPressed: () => Navigator.of(context).pop(),
            padding: const EdgeInsets.all(8),
            constraints: const BoxConstraints(),
          ),
        ],
      ),
    );
  }

  // ── Search bar ───────────────────────────────────────────────────────────

  Widget _buildSearchBar() {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 12),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        decoration: BoxDecoration(
          color: BossColors.recess,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: BossColors.subtleBorder),
        ),
        child: Row(
          children: [
            const Icon(Icons.search, size: 14, color: BossColors.textDim),
            const SizedBox(width: 8),
            Expanded(
              child: TextField(
                controller: _searchCtrl,
                style: const TextStyle(
                    fontSize: 11, color: BossColors.textPrimary),
                decoration: const InputDecoration(
                  hintText: 'Search captures...',
                  hintStyle:
                      TextStyle(fontSize: 11, color: BossColors.textDim),
                  isDense: true,
                  border: InputBorder.none,
                  contentPadding: EdgeInsets.zero,
                ),
                onSubmitted: (_) => _search(),
              ),
            ),
            GestureDetector(
              onTap: _search,
              child: const Text(
                'GO',
                style: TextStyle(
                  fontSize: 9,
                  letterSpacing: 1.4,
                  fontWeight: FontWeight.w600,
                  color: BossColors.led,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── Filter chip row ──────────────────────────────────────────────────────

  Widget _buildFilterRow() {
    return SizedBox(
      height: 36,
      child: ListView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 12),
        children: _BrowseFilter.values.map((f) {
          final isActive = _filter == f;
          return Padding(
            padding: const EdgeInsets.only(right: 6),
            child: GestureDetector(
              onTap: () => setState(() => _filter = f),
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 150),
                padding: const EdgeInsets.symmetric(
                    horizontal: 12, vertical: 6),
                decoration: BoxDecoration(
                  color: isActive
                      ? BossColors.bossBtn
                      : BossColors.recess,
                  border: Border.all(
                    color: isActive
                        ? BossColors.bossBtnBorder
                        : BossColors.subtleBorder,
                  ),
                  borderRadius: BorderRadius.circular(16),
                ),
                child: Text(
                  f.label,
                  style: TextStyle(
                    fontSize: 9,
                    fontWeight: isActive
                        ? FontWeight.w600
                        : FontWeight.w400,
                    letterSpacing: 1.2,
                    color: isActive
                        ? BossColors.textPrimary
                        : BossColors.textDim,
                  ),
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  // ── Catalog results ──────────────────────────────────────────────────────

  Widget _buildResults(NamLibraryState state, ScrollController scrollCtrl) {
    if (state.isBrowsing) {
      return const Center(
        child: CircularProgressIndicator(
          valueColor: AlwaysStoppedAnimation(BossColors.led),
          strokeWidth: 2,
        ),
      );
    }
    if (state.browseError != null) {
      return Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          state.browseError!,
          textAlign: TextAlign.center,
          style: const TextStyle(
              fontSize: 9,
              letterSpacing: 1,
              color: BossColors.ledRed),
        ),
      );
    }
    if (state.browseCatalog.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 32),
        child: Text(
          'SEARCH TO BROWSE CAPTURES',
          textAlign: TextAlign.center,
          style: TextStyle(
              fontSize: 9,
              letterSpacing: 1.4,
              color: BossColors.textDim),
        ),
      );
    }

    final filtered = _applyBrowseFilter(state.browseCatalog);
    return ListView.builder(
      controller: scrollCtrl,
      padding:
          const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      itemCount: filtered.length,
      itemBuilder: (_, i) => _BrowseResultRow(
        capture: filtered[i],
        onAdd: () => _addToLibrary(filtered[i]),
      ),
    );
  }

  // ── Not-connected state ──────────────────────────────────────────────────

  Widget _buildNotConnected(BuildContext context) {
    final session = ref.watch(tone3000SessionProvider);
    final isAuthenticating =
        session.status == Tone3000SessionStatus.authenticating;
    final hasError = session.status == Tone3000SessionStatus.error;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: BossModule(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Icon(
              hasError ? Icons.error_outline : Icons.cloud_off_outlined,
              size: 36,
              color: hasError ? BossColors.ledRed : BossColors.textDim,
            ),
            const SizedBox(height: 14),
            Text(
              hasError
                  ? (session.errorMessage ?? 'SIGN-IN FAILED — TRY AGAIN')
                  : 'SIGN IN TO YOUR TONE3000 ACCOUNT TO BROWSE 100K+ CAPTURES',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 11,
                letterSpacing: 0.6,
                color:
                    hasError ? BossColors.ledRed : BossColors.textSecondary,
                height: 1.6,
              ),
            ),
            const SizedBox(height: 20),
            if (isAuthenticating)
              const Center(
                child: SizedBox(
                  width: 24,
                  height: 24,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    valueColor:
                        AlwaysStoppedAnimation(BossColors.led),
                  ),
                ),
              )
            else
              BossActionButton(
                label: 'SIGN IN TO TONE3000',
                icon: const Icon(Icons.login_outlined, size: 14),
                onTap: () =>
                    ref.read(tone3000AuthProvider.notifier).signIn(),
              ),
          ],
        ),
      ),
    );
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  List<NamCapture> _applyBrowseFilter(List<NamCapture> all) {
    return switch (_filter) {
      _BrowseFilter.all => all,
      _BrowseFilter.amps =>
          all.where((c) => c.gearType == NamGearType.amp).toList(),
      _BrowseFilter.cabs =>
          all.where((c) => c.gearType == NamGearType.cab).toList(),
      _BrowseFilter.fullChain =>
          all.where((c) => c.gearType == NamGearType.ampCab).toList(),
      _BrowseFilter.effects => all
          .where((c) => [
                NamGearType.drive,
                NamGearType.comp,
                NamGearType.gate,
                NamGearType.mod,
                NamGearType.delay,
                NamGearType.reverb,
                NamGearType.eq,
                NamGearType.pedal,
              ].contains(c.gearType))
          .toList(),
    };
  }

  void _addToLibrary(NamCapture capture) {
    final id = capture.metadata.tone3000Id;
    if (id == null) return;
    ref.read(namLibraryProvider.notifier).downloadCapture(id);
    if (mounted) Navigator.of(context).pop();
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Browse result row
// ─────────────────────────────────────────────────────────────────────────────

class _BrowseResultRow extends StatelessWidget {
  const _BrowseResultRow(
      {required this.capture, required this.onAdd});
  final NamCapture capture;
  final VoidCallback onAdd;

  Color get _typeColor => switch (capture.gearType) {
        NamGearType.amp => BossColors.blockColors['nam']!,
        NamGearType.ampCab => BossColors.blockColors['cab']!,
        NamGearType.cab => BossColors.blockColors['cab']!,
        NamGearType.reverb => BossColors.blockColors['reverb']!,
        NamGearType.delay => BossColors.blockColors['delay']!,
        NamGearType.comp => BossColors.blockColors['comp']!,
        NamGearType.gate => BossColors.blockColors['gate']!,
        NamGearType.mod => BossColors.blockColors['mod']!,
        NamGearType.eq => BossColors.blockColors['eq']!,
        _ => BossColors.blockColors['drive']!,
      };

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 10),
      decoration: const BoxDecoration(
        border: Border(
            bottom: BorderSide(color: Color(0x40727A80), width: 1)),
      ),
      child: Row(
        children: [
          // Color accent bar
          Container(
            width: 3,
            height: 36,
            decoration: BoxDecoration(
              color: _typeColor,
              borderRadius: BorderRadius.circular(2),
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  capture.name,
                  style: const TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                      color: BossColors.textPrimary),
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 3),
                Row(
                  children: [
                    _TypeBadge(gearType: capture.gearType),
                    if (capture.metadata.creatorName != null) ...[
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          capture.metadata.creatorName!,
                          style: const TextStyle(
                              fontSize: 8,
                              letterSpacing: 0.5,
                              color: BossColors.textDim),
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ],
                    const SizedBox(width: 6),
                    Text(
                      '${capture.metadata.downloadCount}↓',
                      style: const TextStyle(
                          fontFamily: 'ShareTechMono',
                          fontSize: 8,
                          color: BossColors.textDim),
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          // ADD button
          GestureDetector(
            onTap: onAdd,
            child: Container(
              padding: const EdgeInsets.symmetric(
                  horizontal: 8, vertical: 5),
              decoration: BoxDecoration(
                border: Border.all(
                    color: BossColors.led.withOpacity(0.6), width: 1),
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Text(
                'ADD',
                style: TextStyle(
                  fontSize: 7.5,
                  letterSpacing: 0.8,
                  fontWeight: FontWeight.w600,
                  color: BossColors.led,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _TypeBadge extends StatelessWidget {
  const _TypeBadge({required this.gearType});
  final NamGearType gearType;

  @override
  Widget build(BuildContext context) {
    final color = switch (gearType) {
      NamGearType.amp => BossColors.blockColors['nam']!,
      NamGearType.ampCab => BossColors.blockColors['cab']!,
      NamGearType.cab => BossColors.blockColors['cab']!,
      NamGearType.reverb => BossColors.blockColors['reverb']!,
      NamGearType.delay => BossColors.blockColors['delay']!,
      NamGearType.comp => BossColors.blockColors['comp']!,
      NamGearType.gate => BossColors.blockColors['gate']!,
      NamGearType.mod => BossColors.blockColors['mod']!,
      NamGearType.eq => BossColors.blockColors['eq']!,
      _ => BossColors.blockColors['drive']!,
    };
    return Container(
      padding:
          const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
      decoration: BoxDecoration(
        color: color.withOpacity(0.18),
        border: Border.all(
            color: color.withOpacity(0.55), width: 1),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Text(
        gearType.shortLabel,
        style: TextStyle(
          fontSize: 7,
          letterSpacing: 0.8,
          fontWeight: FontWeight.w600,
          color: color,
        ),
      ),
    );
  }
}
