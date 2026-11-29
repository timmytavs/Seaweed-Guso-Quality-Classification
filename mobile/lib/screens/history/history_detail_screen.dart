import 'dart:io';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../app/theme.dart';
import '../../models/classification_record.dart';
import '../../providers/settings_provider.dart';
import '../../data/seaweed_data.dart';
import '../../models/seaweed_info.dart';

class HistoryDetailScreen extends StatelessWidget {
  final ClassificationRecord record;

  const HistoryDetailScreen({super.key, required this.record});

  @override
  Widget build(BuildContext context) {
    final settingsProvider = context.watch<SettingsProvider>();

    final SeaweedInfo? seaweed = SeaweedData.findByClassificationLabel(
      record.species,
    );

    return Scaffold(
      backgroundColor: AppColors.background,
      appBar: AppBar(
        backgroundColor: AppColors.surfaceDark,
        foregroundColor: AppColors.textPrimary,
        elevation: 0,
        title: const Text('Classification Details'),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildImage(),
              const SizedBox(height: AppSpacing.lg),
              _buildResultCard(
                context,
                seaweed: seaweed,
                showConfidence: settingsProvider.showConfidence,
                showImageQuality: settingsProvider.showImageQuality,
              ),
              if (record.result.hasSavedImageMeasurements) ...[
                const SizedBox(height: AppSpacing.lg),
                _buildSavedMeasurementsCard(context),
              ],
              const SizedBox(height: AppSpacing.lg),
              _buildSavedInfoCard(context),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildImage() {
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.large),
      child: AspectRatio(
        aspectRatio: 1,
        child: Image.file(
          File(record.imagePath),
          width: double.infinity,
          fit: BoxFit.cover,
          errorBuilder: (context, error, stackTrace) {
            return Container(
              color: AppColors.surfaceDark,
              child: const Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      Icons.broken_image_outlined,
                      color: AppColors.textMuted,
                      size: 52,
                    ),
                    SizedBox(height: AppSpacing.sm),
                    Text(
                      'Image unavailable',
                      style: TextStyle(color: AppColors.textMuted),
                    ),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  Widget _buildResultCard(
    BuildContext context, {
    required SeaweedInfo? seaweed,
    required bool showConfidence,
    required bool showImageQuality,
  }) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(AppSpacing.lg),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.large),
        border: Border.all(color: AppColors.primary, width: 1.2),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(
                Icons.eco_outlined,
                color: AppColors.primary,
                size: 24,
              ),
              const SizedBox(width: AppSpacing.sm),
              Text(
                'Classification Result',
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                  color: AppColors.textPrimary,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.lg),

          Text(
            'Species',
            style: Theme.of(context).textTheme.bodySmall
                ?.copyWith(color: AppColors.textMuted),
          ),
          const SizedBox(height: 4),
          Text(
            record.species,
            style: Theme.of(context).textTheme.titleLarge?.copyWith(
              color: AppColors.primary,
              fontWeight: FontWeight.w700,
            ),
          ),

          if (seaweed != null) ...[
            const SizedBox(height: AppSpacing.md),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(AppSpacing.md),
              decoration: BoxDecoration(
                color: AppColors.surfaceDark,
                borderRadius: BorderRadius.circular(AppRadius.medium),
                border: Border.all(color: AppColors.borderLight),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Seaweed Information',
                    style: Theme.of(context).textTheme.titleSmall?.copyWith(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text(
                    'Scientific Name',
                    style: Theme.of(context).textTheme.bodySmall
                        ?.copyWith(color: AppColors.textMuted),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    seaweed.scientificName,
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                      color: AppColors.textPrimary,
                      fontStyle: FontStyle.italic,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text(
                    'Common Name',
                    style: Theme.of(context).textTheme.bodySmall
                        ?.copyWith(color: AppColors.textMuted),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    seaweed.englishName,
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text(
                    'Local Name',
                    style: Theme.of(context).textTheme.bodySmall
                        ?.copyWith(color: AppColors.textMuted),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    seaweed.bisayaName,
                    style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text(
                    'Description',
                    style: Theme.of(context).textTheme.bodySmall
                        ?.copyWith(color: AppColors.textMuted),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    seaweed.englishDescription,
                    style: Theme.of(context).textTheme.bodyMedium
                        ?.copyWith(color: AppColors.textSecondary, height: 1.5),
                  ),
                ],
              ),
            ),
          ],

          const SizedBox(height: AppSpacing.md),

          if (record.result.hasQualityGrade) ...[
            _buildResultMetricCard(
              context,
              icon: Icons.workspace_premium_outlined,
              label: 'Quality Grade',
              value: record.result.qualityGrade!,
            ),
            const SizedBox(height: AppSpacing.sm),
          ],

          if (showConfidence ||
              (showImageQuality && record.result.hasImageQuality)) ...[
            if (showConfidence)
              _buildResultMetricCard(
                context,
                icon: Icons.analytics_outlined,
                label: 'Confidence',
                value: record.formattedConfidence,
              ),
            if (showConfidence &&
                showImageQuality &&
                record.result.hasImageQuality)
              const SizedBox(height: AppSpacing.sm),
            if (showImageQuality && record.result.hasImageQuality)
              _buildResultMetricCard(
                context,
                icon: Icons.image_outlined,
                label: 'Image Quality',
                value: record.result.imageQuality!,
              ),
            const SizedBox(height: AppSpacing.md),
          ],

          if (record.result.hasSummary) ...[
            const SizedBox(height: AppSpacing.md),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(AppSpacing.md),
              decoration: BoxDecoration(
                color: AppColors.surfaceDark,
                borderRadius: BorderRadius.circular(AppRadius.medium),
                border: Border.all(color: AppColors.borderLight),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(
                        Icons.description_outlined,
                        color: AppColors.primary,
                        size: 21,
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Text(
                        'Summary',
                        style: Theme.of(context).textTheme.titleSmall?.copyWith(
                          color: AppColors.textPrimary,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: AppSpacing.md),
                  Text(
                    record.result.summary!,
                    style: Theme.of(context).textTheme.bodyMedium
                        ?.copyWith(color: AppColors.textSecondary, height: 1.5),
                  ),
                ],
              ),
            ),
          ],

          if (record.result.hasObservedCharacteristics) ...[
            const SizedBox(height: AppSpacing.md),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(AppSpacing.md),
              decoration: BoxDecoration(
                color: AppColors.surfaceDark,
                borderRadius: BorderRadius.circular(AppRadius.medium),
                border: Border.all(color: AppColors.borderLight),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(
                        Icons.visibility_outlined,
                        color: AppColors.primary,
                        size: 21,
                      ),
                      const SizedBox(width: AppSpacing.sm),
                      Text(
                        'Observed Characteristics',
                        style: Theme.of(context).textTheme.titleSmall?.copyWith(
                          color: AppColors.textPrimary,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ],
                  ),
                  if (record.result.hasColor) ...[
                    const SizedBox(height: AppSpacing.md),
                    _buildCharacteristicRow(
                      context,
                      label: 'Color',
                      value: record.result.color!,
                    ),
                  ],
                  if (record.result.hasVisualTexture) ...[
                    const SizedBox(height: AppSpacing.md),
                    _buildCharacteristicRow(
                      context,
                      label: 'Visual Texture',
                      value: record.result.visualTexture!,
                    ),
                  ],
                  if (record.result.hasSurfaceCondition) ...[
                    const SizedBox(height: AppSpacing.md),
                    _buildCharacteristicRow(
                      context,
                      label: 'Surface Condition',
                      value: record.result.surfaceCondition!,
                    ),
                  ],
                  if (record.result.hasVisibleDefects) ...[
                    const SizedBox(height: AppSpacing.md),
                    _buildCharacteristicRow(
                      context,
                      label: 'Visible Defects',
                      value: record.result.visibleDefects!,
                    ),
                  ],
                ],
              ),
            ),
          ],

          if (record.modelName != null &&
              record.modelName!.trim().isNotEmpty) ...[
            const SizedBox(height: AppSpacing.lg),
            Text(
              'Model',
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: AppColors.textMuted),
            ),
            const SizedBox(height: 4),
            Text(
              record.modelName!,
              style: Theme.of(context).textTheme.bodyMedium
                  ?.copyWith(color: AppColors.textSecondary),
            ),
          ],
        ],
      ),
    );
  }

  // Saved data comes from analysis_result.image_features.
  // The mobile screen does not recompute the measurements.
  Widget _buildSavedMeasurementsCard(BuildContext context) {
    final result = record.result;
    final colorEntries =
        result.colorDistribution.entries
            .where((entry) => entry.key.trim().isNotEmpty && entry.value >= 0)
            .toList()
          ..sort((a, b) => b.value.compareTo(a.value));

    final statistics = <MapEntry<String, String>>[];

    void addStatistic(String label, String? value) {
      if (value != null && value.trim().isNotEmpty) {
        statistics.add(MapEntry(label, value));
      }
    }

    addStatistic('Image Resolution', result.imageResolution);
    addStatistic('Brightness (0–255)', result.brightness?.toStringAsFixed(2));
    addStatistic('Contrast', result.contrast?.toStringAsFixed(2));
    addStatistic('Sharpness Score', result.sharpnessScore?.toStringAsFixed(2));
    addStatistic(
      'Texture Variation',
      result.textureVariation?.toStringAsFixed(2),
    );
    addStatistic(
      'Visible Edge Pixels',
      result.edgeDensityPercentage == null
          ? null
          : '${result.edgeDensityPercentage!.toStringAsFixed(2)}%',
    );

    final hasColorDetails =
        colorEntries.isNotEmpty || result.analyzedPixelPercentage != null;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(AppSpacing.lg),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.large),
        border: Border.all(color: AppColors.primary, width: 1.2),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(
                Icons.bar_chart_rounded,
                color: AppColors.primary,
                size: 24,
              ),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: Text(
                  'Saved Image Measurements',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                    color: AppColors.textPrimary,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ],
          ),
          if (hasColorDetails) ...[
            const SizedBox(height: AppSpacing.lg),
            Text(
              'Image Color Distribution',
              style: Theme.of(context).textTheme.titleSmall?.copyWith(
                color: AppColors.textPrimary,
                fontWeight: FontWeight.w700,
              ),
            ),
            for (final entry in colorEntries) ...[
              const SizedBox(height: AppSpacing.md),
              _buildColorDistributionRow(
                context,
                colorName: entry.key,
                percentage: entry.value,
              ),
            ],
            if (result.analyzedPixelPercentage != null) ...[
              const SizedBox(height: AppSpacing.md),
              Text(
                '${result.analyzedPixelPercentage!.toStringAsFixed(2)}% '
                'of photo pixels were included in color analysis.',
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(color: AppColors.textSecondary, height: 1.4),
              ),
            ],
            const SizedBox(height: AppSpacing.sm),
            Text(
              'Color bars describe the analyzed pixels in the whole photo, '
              'including its background. They are not direct biological '
              'quality measurements.',
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: AppColors.textMuted, height: 1.4),
            ),
          ],
          if (statistics.isNotEmpty) ...[
            if (hasColorDetails) ...[
              const SizedBox(height: AppSpacing.lg),
              Divider(color: AppColors.borderLight),
              const SizedBox(height: AppSpacing.md),
            ] else
              const SizedBox(height: AppSpacing.lg),
            Text(
              'Photo and Texture Statistics',
              style: Theme.of(context).textTheme.titleSmall?.copyWith(
                color: AppColors.textPrimary,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            LayoutBuilder(
              builder: (context, constraints) {
                final oneColumn = constraints.maxWidth < 260;
                final tileWidth = oneColumn
                    ? constraints.maxWidth
                    : (constraints.maxWidth - AppSpacing.sm) / 2;

                return Wrap(
                  spacing: AppSpacing.sm,
                  runSpacing: AppSpacing.sm,
                  children: [
                    for (final item in statistics)
                      SizedBox(
                        width: tileWidth,
                        child: _buildStatisticTile(
                          context,
                          label: item.key,
                          value: item.value,
                        ),
                      ),
                  ],
                );
              },
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildColorDistributionRow(
    BuildContext context, {
    required String colorName,
    required double percentage,
  }) {
    final progress = percentage.clamp(0.0, 100.0).toDouble() / 100;
    final barColor = _colorForName(colorName);
    final readableName = colorName.trim().replaceAll('_', ' ');
    final displayedName = readableName.isEmpty
        ? colorName
        : '${readableName[0].toUpperCase()}${readableName.substring(1)}';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                displayedName,
                style: Theme.of(context).textTheme.bodySmall
                    ?.copyWith(color: AppColors.textSecondary),
              ),
            ),
            Text(
              '${percentage.toStringAsFixed(2)}%',
              style: Theme.of(context).textTheme.bodySmall?.copyWith(
                color: AppColors.textPrimary,
                fontWeight: FontWeight.w700,
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(AppRadius.medium),
          child: LinearProgressIndicator(
            value: progress,
            minHeight: 9,
            backgroundColor: AppColors.borderLight,
            valueColor: AlwaysStoppedAnimation<Color>(barColor),
          ),
        ),
      ],
    );
  }

  Color _colorForName(String name) {
    switch (name.trim().toLowerCase()) {
      case 'green':
        return const Color(0xFF7DD64C);
      case 'blue':
        return const Color(0xFF5BA5E4);
      case 'brown':
        return const Color(0xFFA87B54);
      case 'yellow':
        return const Color(0xFFE3CC55);
      case 'red':
        return const Color(0xFFE96268);
      case 'orange':
        return const Color(0xFFF6A658);
      case 'purple':
        return const Color(0xFFAF89D9);
      case 'pink':
        return const Color(0xFFE49CC0);
      default:
        return AppColors.primary;
    }
  }

  Widget _buildStatisticTile(
    BuildContext context, {
    required String label,
    required String value,
  }) {
    return Container(
      constraints: const BoxConstraints(minHeight: 102),
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: AppColors.surfaceDark,
        borderRadius: BorderRadius.circular(AppRadius.medium),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Text(
            label,
            style: Theme.of(context).textTheme.bodySmall
                ?.copyWith(color: AppColors.textMuted),
          ),
          const SizedBox(height: 6),
          Text(
            value,
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
              color: AppColors.textPrimary,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildResultMetricCard(
    BuildContext context, {
    required IconData icon,
    required String label,
    required String value,
  }) {
    return Container(
      width: double.infinity,
      constraints: const BoxConstraints(minHeight: 118),
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: AppColors.surfaceDark,
        borderRadius: BorderRadius.circular(AppRadius.medium),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(icon, color: AppColors.primary, size: 22),
          const SizedBox(height: AppSpacing.sm),
          Text(
            label,
            style: Theme.of(context).textTheme.bodySmall
                ?.copyWith(color: AppColors.textMuted),
          ),
          const SizedBox(height: 4),
          Text(
            value,
            style: Theme.of(context).textTheme.titleSmall?.copyWith(
              color: AppColors.textPrimary,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildCharacteristicRow(
    BuildContext context, {
    required String label,
    required String value,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: Theme.of(context).textTheme.bodySmall
              ?.copyWith(color: AppColors.textMuted),
        ),
        const SizedBox(height: 4),
        Text(
          value,
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
            color: AppColors.textPrimary,
            fontWeight: FontWeight.w600,
            height: 1.4,
          ),
        ),
      ],
    );
  }

  Widget _buildSavedInfoCard(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(AppSpacing.lg),
      decoration: BoxDecoration(
        color: AppColors.surfaceDark,
        borderRadius: BorderRadius.circular(AppRadius.large),
        border: Border.all(color: AppColors.borderLight),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(
                Icons.history_outlined,
                color: AppColors.primary,
                size: 22,
              ),
              const SizedBox(width: AppSpacing.sm),
              Text(
                'Saved Record',
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                  color: AppColors.textPrimary,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.lg),
          _buildInfoRow(
            context,
            label: 'Record ID',
            value: record.id.toString(),
          ),
          const SizedBox(height: AppSpacing.md),
          _buildInfoRow(
            context,
            label: 'Saved Date',
            value: _formatDate(record.createdAt),
          ),
          const SizedBox(height: AppSpacing.md),
          _buildInfoRow(
            context,
            label: 'Image Location',
            value: record.imagePath,
          ),
        ],
      ),
    );
  }

  Widget _buildInfoRow(
    BuildContext context, {
    required String label,
    required String value,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: Theme.of(context).textTheme.bodySmall
              ?.copyWith(color: AppColors.textMuted),
        ),
        const SizedBox(height: 4),
        Text(
          value.trim().isEmpty ? 'Not available' : value,
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
            color: AppColors.textPrimary,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    );
  }

  String _formatDate(DateTime date) {
    final month = date.month.toString().padLeft(2, '0');
    final day = date.day.toString().padLeft(2, '0');
    final hour = date.hour.toString().padLeft(2, '0');
    final minute = date.minute.toString().padLeft(2, '0');

    return '${date.year}-$month-$day  $hour:$minute';
  }
}
