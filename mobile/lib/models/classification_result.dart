class ClassificationResult {
  final int? classificationId;

  final String species;
  final double confidence;
  final String? modelName;

  final String? imageQuality;

  final String? qualityGrade;
  // Kept for compatibility with older saved records. The UI does not show it.
  final String? freshness;
  final String? summary;

  final String? color;
  final String? visualTexture;
  final String? surfaceCondition;
  final String? visibleDefects;

  // The original saved analysis and its nested image measurements.
  final Map<String, dynamic>? analysisResult;
  final Map<String, dynamic>? imageFeatures;

  const ClassificationResult({
    this.classificationId,
    required this.species,
    required this.confidence,
    this.modelName,
    this.imageQuality,
    this.qualityGrade,
    this.freshness,
    this.summary,
    this.color,
    this.visualTexture,
    this.surfaceCondition,
    this.visibleDefects,
    this.analysisResult,
    this.imageFeatures,
  });

  factory ClassificationResult.fromJson(Map<String, dynamic> json) {
    final analysis = _asMap(json['analysis_result']);
    final features =
        _asMap(json['image_features']) ?? _asMap(analysis?['image_features']);

    return ClassificationResult(
      classificationId: _parseInt(json['classification_id'] ?? json['id']),
      species:
          _text(json['species']) ?? _text(analysis?['species']) ?? 'Unknown',
      confidence: _parseDouble(
        json['confidence'] ??
            json['confidence_score'] ??
            analysis?['confidence'] ??
            analysis?['confidence_score'],
      ),
      modelName:
          _text(json['model_name']) ??
          _text(json['model']) ??
          _text(analysis?['model_name']),
      imageQuality:
          _text(json['image_quality']) ?? _text(analysis?['image_quality']),
      qualityGrade:
          _text(json['quality_grade']) ?? _text(analysis?['quality_grade']),
      freshness: _text(json['freshness']) ?? _text(analysis?['freshness']),
      summary: _text(json['summary']) ?? _text(analysis?['summary']),
      color: _text(json['color']) ?? _text(analysis?['color']),
      visualTexture:
          _text(json['visual_texture']) ?? _text(analysis?['visual_texture']),
      surfaceCondition:
          _text(json['surface_condition']) ??
          _text(analysis?['surface_condition']),
      visibleDefects:
          _text(json['visible_defects']) ?? _text(analysis?['visible_defects']),
      analysisResult: analysis,
      imageFeatures: features,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'classification_id': classificationId,
      'species': species,
      'confidence': confidence,
      'model_name': modelName,
      'image_quality': imageQuality,
      'quality_grade': qualityGrade,
      'freshness': freshness,
      'summary': summary,
      'color': color,
      'visual_texture': visualTexture,
      'surface_condition': surfaceCondition,
      'visible_defects': visibleDefects,
      if (analysisResult != null) 'analysis_result': analysisResult,
      if (imageFeatures != null) 'image_features': imageFeatures,
    };
  }

  double get confidencePercentage {
    if (confidence <= 1) {
      return confidence * 100;
    }
    return confidence;
  }

  String get formattedConfidence {
    return '${confidencePercentage.toStringAsFixed(2)}%';
  }

  bool get hasImageQuality =>
      imageQuality != null && imageQuality!.trim().isNotEmpty;

  bool get hasQualityGrade =>
      qualityGrade != null && qualityGrade!.trim().isNotEmpty;

  bool get hasFreshness => freshness != null && freshness!.trim().isNotEmpty;

  bool get hasSummary => summary != null && summary!.trim().isNotEmpty;

  bool get hasObservedCharacteristics =>
      hasColor || hasVisualTexture || hasSurfaceCondition || hasVisibleDefects;

  bool get hasColor => color != null && color!.trim().isNotEmpty;

  bool get hasVisualTexture =>
      visualTexture != null && visualTexture!.trim().isNotEmpty;

  bool get hasSurfaceCondition =>
      surfaceCondition != null && surfaceCondition!.trim().isNotEmpty;

  bool get hasVisibleDefects =>
      visibleDefects != null && visibleDefects!.trim().isNotEmpty;

  Map<String, dynamic>? get _colorFeatures => _asMap(imageFeatures?['color']);

  Map<String, dynamic>? get _qualityFeatures =>
      _asMap(imageFeatures?['image_quality']);

  Map<String, dynamic>? get _textureFeatures =>
      _asMap(imageFeatures?['texture']);

  // Color values describe the photograph, including any background.
  // They must not be interpreted as biological freshness measurements.
  Map<String, double> get colorDistribution {
    final values = _asMap(_colorFeatures?['color_distribution']);
    if (values == null) return const <String, double>{};

    final result = <String, double>{};
    for (final entry in values.entries) {
      final percentage = _parseOptionalDouble(entry.value);
      if (percentage != null) {
        result[entry.key] = percentage;
      }
    }
    return result;
  }

  double? get analyzedPixelPercentage =>
      _parseOptionalDouble(_colorFeatures?['analyzed_pixel_percentage']);

  int? get imageWidth => _parseInt(_qualityFeatures?['width']);

  int? get imageHeight => _parseInt(_qualityFeatures?['height']);

  String? get imageResolution {
    final width = imageWidth;
    final height = imageHeight;
    if (width == null || height == null || width <= 0 || height <= 0) {
      return null;
    }
    return '$width × $height pixels';
  }

  double? get brightness =>
      _parseOptionalDouble(_qualityFeatures?['brightness']);

  double? get contrast => _parseOptionalDouble(_qualityFeatures?['contrast']);

  double? get sharpnessScore =>
      _parseOptionalDouble(_qualityFeatures?['sharpness_score']);

  double? get textureVariation =>
      _parseOptionalDouble(_textureFeatures?['texture_variation']);

  double? get edgeDensityPercentage =>
      _parseOptionalDouble(_textureFeatures?['edge_density_percentage']);

  List<String> get imageQualityIssues {
    final raw = _qualityFeatures?['issues'];
    if (raw is! List) return const <String>[];
    return raw.map(_text).whereType<String>().toList(growable: false);
  }

  bool get hasSavedImageMeasurements =>
      colorDistribution.isNotEmpty ||
      analyzedPixelPercentage != null ||
      imageResolution != null ||
      brightness != null ||
      contrast != null ||
      sharpnessScore != null ||
      textureVariation != null ||
      edgeDensityPercentage != null;

  static Map<String, dynamic>? _asMap(dynamic value) {
    if (value is Map<String, dynamic>) return value;
    if (value is Map) {
      final result = <String, dynamic>{};
      for (final entry in value.entries) {
        if (entry.key is String) {
          result[entry.key as String] = entry.value;
        }
      }
      return result;
    }
    return null;
  }

  static String? _text(dynamic value) {
    if (value == null || value is Map || value is List) return null;
    final text = value.toString().trim();
    return text.isEmpty ? null : text;
  }

  static double? _parseOptionalDouble(dynamic value) {
    if (value == null) return null;
    final parsed = value is num
        ? value.toDouble()
        : double.tryParse(value.toString().trim().replaceAll('%', ''));
    if (parsed == null || !parsed.isFinite) return null;
    return parsed;
  }

  static double _parseDouble(dynamic value) {
    return _parseOptionalDouble(value) ?? 0.0;
  }

  static int? _parseInt(dynamic value) {
    if (value == null) return null;
    if (value is int) return value;
    if (value is num && value.isFinite && value == value.truncateToDouble()) {
      return value.toInt();
    }
    return int.tryParse(value.toString().trim());
  }
}
