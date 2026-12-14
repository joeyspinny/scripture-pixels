/**
 * Scripture Pixels Browser & Node ES Module Exporters (Zero Dependencies)
 *
 * Parity implementation of `exporters/export_all.py` for in-browser live export
 * inside Scripture Pixels Studio and any ES Module JavaScript runtime.
 *
 * Exports:
 *   - validateSpix(doc) -> string[] (empty array means valid)
 *   - exportW3CWebAnnotation(doc, baseUri?) -> object (W3C Web Annotation JSON-LD)
 *   - exportScriptureBurrito(doc) -> object (Scripture Burrito / Clear-Bible Alignments JSON)
 *   - exportTeiXml(doc) -> string (TEI P5 XML)
 *   - exportAll(doc, baseUri?) -> { w3c, burrito, tei, w3cText, burritoText, teiText }
 *   - downloadExport(filename, content, mimeType?) -> void (browser download helper)
 */

const VALID_SCHEMA_VERSIONS = new Set(["1.0.0", "1.1.0"]);
const ID_RE = /^[A-Za-z0-9._:-]+$/;
const LANG_RE = /^[a-z]{3}$/;
const SCRIPT_RE = /^[a-z0-9_]+$/;
const SHA256_RE = /^[a-fA-F0-9]{64}$/;
const MACULA_ID_RE = /^[on][0-9]{11,13}$/;
const ISO_DATETIME_RE =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;

const VALID_TRADITIONS = new Set(["OT", "NT"]);
const VALID_DIRECTIONS = new Set(["ltr", "rtl"]);
const VALID_RELATIONS = new Set([
  "exact",
  "variant",
  "orthographic",
  "nomen_sacrum",
  "ketiv_qere",
  "addition",
  "omission",
  "lacuna",
]);
const VALID_SCRIBE_HANDS = new Set([
  "original",
  "corrector_1",
  "corrector_2",
  "marginalia",
  "unknown",
]);
const VALID_METHODS = new Set([
  "kraken_ctc_forced_align",
  "projection_forced_align",
  "moe_consensus_v1",
  "hybrid_ctc_vlm_batch",
  "human_verified",
  "manual",
]);
const VALID_STATUSES = new Set([
  "auto_aligned",
  "moe_consensus",
  "needs_review",
  "human_verified",
  "flagged_unmatchable",
  "approximate",
]);
const VALID_FLAG_REASONS = new Set([
  "lacuna",
  "damage",
  "variant_omission",
  "unclear_ink",
  "other",
  null,
  undefined,
]);
const VALID_JUDGE_VERDICTS = new Set([
  "clean_match",
  "boundary_shift",
  "orthographic",
  "nomen_sacrum",
  "variant_or_omission",
  "stain_uncertain",
  "marginalia_insertion",
  null,
]);
const VALID_CONSENSUS_TIERS = new Set([
  "tier1_consensus",
  "tier2_anomaly",
  "tier3_philological",
]);

const LICENSE_URI_MAP = {
  "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
  "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
  "CC-BY-SA-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
};

const TOP_LEVEL_KEYS = new Set([
  "schema_version",
  "document_id",
  "license",
  "generated_at",
  "generator",
  "witness",
  "surface",
  "surfaces",
  "batch_metrics",
  "words",
]);
const WITNESS_KEYS = new Set([
  "witness_id",
  "name",
  "shelfmark",
  "tradition",
  "language",
  "script",
  "date_range",
  "holding_institution",
  "license_note",
  "reading_direction",
  "catalog_uri",
]);
const SURFACE_KEYS = new Set([
  "surface_id",
  "folio",
  "iiif_manifest",
  "iiif_canvas",
  "iiif_image_service",
  "fallback_image_url",
  "image_width",
  "image_height",
  "sha256",
  "copyright_note",
  "lines",
  "columns",
]);
const WORD_KEYS = new Set([
  "id",
  "sequence_index",
  "surface_id",
  "verse_ref",
  "canonical_word_ids",
  "diplomatic_text",
  "normalized_text",
  "lemma",
  "gloss_en",
  "strongs",
  "morphology",
  "relation",
  "scribe_hand",
  "regions",
  "provenance",
  "notes",
  "textual_criticism",
]);
const REGION_KEYS = new Set([
  "coord_space",
  "polygon",
  "bbox",
  "line_index",
  "column_index",
  "part_index",
  "surface_id",
]);
const PROVENANCE_KEYS = new Set([
  "method",
  "confidence",
  "status",
  "flag_reason",
  "reviewer",
  "updated_at",
  "notes",
  "experts",
]);
const EXPERTS_KEYS = new Set([
  "layout_snr",
  "aligner_score",
  "aligner_method",
  "vlm_blind_text",
  "vlm_edit_distance",
  "vlm_damage_flag",
  "judge_verdict",
  "judge_rationale",
  "consensus_tier",
  "paleography_resolution",
]);
const BATCH_METRICS_KEYS = new Set([
  "folios_processed",
  "strips_evaluated",
  "total_words",
  "moe_consensus_count",
  "needs_review_count",
  "consensus_rate",
  "total_verses",
  "recognized_verses",
  "verse_recognition_rate",
  "gemini_model",
  "gemini_input_tokens",
  "gemini_output_tokens",
  "estimated_batch_cost_usd",
  "elapsed_seconds",
]);

function isPlainObject(val) {
  return val !== null && typeof val === "object" && !Array.isArray(val);
}

function isInt(val) {
  return typeof val === "number" && Number.isInteger(val);
}

function isNum(val) {
  return typeof val === "number" && Number.isFinite(val);
}

function isBool(val) {
  return typeof val === "boolean";
}

function isUnitFloat(val) {
  return isNum(val) && val >= 0 && val <= 1;
}

function checkExtraKeys(obj, allowed, path, errors) {
  for (const key of Object.keys(obj)) {
    if (!allowed.has(key) && !key.startsWith("x_")) {
      errors.push(`${path}: unexpected property '${key}' (custom fields must start with 'x_')`);
    }
  }
}

function validateSurface(surface, path, errors) {
  if (!isPlainObject(surface)) {
    errors.push(`${path}: must be an object`);
    return null;
  }
  checkExtraKeys(surface, SURFACE_KEYS, path, errors);
  for (const req of [
    "surface_id",
    "folio",
    "iiif_manifest",
    "iiif_canvas",
    "iiif_image_service",
    "fallback_image_url",
    "image_width",
    "image_height",
    "sha256",
    "copyright_note",
  ]) {
    if (!(req in surface)) errors.push(`${path}: missing required property '${req}'`);
  }
  let validSid = null;
  if (typeof surface.surface_id !== "string" || !ID_RE.test(surface.surface_id)) {
    errors.push(`${path}.surface_id: must match '^[A-Za-z0-9._:-]+$'`);
  } else {
    validSid = surface.surface_id;
  }
  for (const f of ["folio", "copyright_note"]) {
    if (typeof surface[f] !== "string" || !surface[f]) {
      errors.push(`${path}.${f}: must be a non-empty string`);
    }
  }
  for (const f of ["iiif_manifest", "iiif_canvas", "iiif_image_service", "fallback_image_url"]) {
    if (surface[f] !== null && (typeof surface[f] !== "string" || !surface[f])) {
      errors.push(`${path}.${f}: must be a non-empty string or null`);
    }
  }
  for (const f of ["image_width", "image_height"]) {
    if (!isInt(surface[f]) || surface[f] < 1) {
      errors.push(`${path}.${f}: must be an integer >= 1`);
    }
  }
  if (surface.sha256 !== null && (typeof surface.sha256 !== "string" || !SHA256_RE.test(surface.sha256))) {
    errors.push(`${path}.sha256: must be a 64-char hex string or null`);
  }
  return validSid;
}

/**
 * Validate a Scripture Pixels (.spix.json) document against spec/schema.json v1.0.0 / v1.1.0 rules.
 * @param {unknown} doc
 * @returns {string[]} List of validation error strings (empty when valid).
 */
export function validateSpix(doc) {
  const errors = [];
  if (!isPlainObject(doc)) {
    return ["root: document must be a JSON object"];
  }

  checkExtraKeys(doc, TOP_LEVEL_KEYS, "root", errors);
  for (const req of ["schema_version", "document_id", "license", "witness", "surface", "words"]) {
    if (!(req in doc)) errors.push(`root: missing required property '${req}'`);
  }

  if (typeof doc.schema_version !== "string" || !VALID_SCHEMA_VERSIONS.has(doc.schema_version)) {
    errors.push("root.schema_version: must be '1.0.0' or '1.1.0'");
  }
  if (typeof doc.document_id !== "string" || !ID_RE.test(doc.document_id)) {
    errors.push("root.document_id: must be a non-empty identifier matching '^[A-Za-z0-9._:-]+$'");
  }
  if (typeof doc.license !== "string" || !doc.license) {
    errors.push("root.license: must be a non-empty string");
  }
  if (
    doc.generated_at !== undefined &&
    doc.generated_at !== null &&
    (typeof doc.generated_at !== "string" || !ISO_DATETIME_RE.test(doc.generated_at))
  ) {
    errors.push("root.generated_at: must be an ISO-8601 date-time string or null");
  }

  // Witness
  const witness = doc.witness;
  if (!isPlainObject(witness)) {
    errors.push("witness: must be an object");
  } else {
    checkExtraKeys(witness, WITNESS_KEYS, "witness", errors);
    for (const req of [
      "witness_id",
      "name",
      "shelfmark",
      "tradition",
      "language",
      "script",
      "date_range",
      "holding_institution",
      "license_note",
    ]) {
      if (!(req in witness)) errors.push(`witness: missing required property '${req}'`);
    }
    if (typeof witness.witness_id !== "string" || !ID_RE.test(witness.witness_id)) {
      errors.push("witness.witness_id: must match '^[A-Za-z0-9._:-]+$'");
    }
    for (const f of ["name", "shelfmark", "date_range", "holding_institution", "license_note"]) {
      if (typeof witness[f] !== "string" || !witness[f]) {
        errors.push(`witness.${f}: must be a non-empty string`);
      }
    }
    if (!VALID_TRADITIONS.has(witness.tradition)) {
      errors.push("witness.tradition: must be 'OT' or 'NT'");
    }
    if (typeof witness.language !== "string" || !LANG_RE.test(witness.language)) {
      errors.push("witness.language: must be a 3-letter lowercase ISO 639-3 code");
    }
    if (typeof witness.script !== "string" || !SCRIPT_RE.test(witness.script)) {
      errors.push("witness.script: must match '^[a-z0-9_]+$'");
    }
    if (
      witness.reading_direction !== undefined &&
      !VALID_DIRECTIONS.has(witness.reading_direction)
    ) {
      errors.push("witness.reading_direction: must be 'ltr' or 'rtl'");
    }
  }

  // Primary surface & optional multi-folio surfaces[]
  const knownSurfaceIds = new Set();
  const primarySid = validateSurface(doc.surface, "surface", errors);
  if (primarySid) knownSurfaceIds.add(primarySid);

  if ("surfaces" in doc) {
    const surfaces = doc.surfaces;
    if (!Array.isArray(surfaces) || surfaces.length < 1) {
      errors.push("surfaces: must be a non-empty array of surface objects");
    } else {
      const seenSids = new Set();
      surfaces.forEach((surf, sIdx) => {
        const sSid = validateSurface(surf, `surfaces[${sIdx}]`, errors);
        if (sSid) {
          if (seenSids.has(sSid)) {
            errors.push(`surfaces[${sIdx}].surface_id: duplicate surface_id '${sSid}'`);
          }
          seenSids.add(sSid);
          knownSurfaceIds.add(sSid);
        }
      });
    }
  }

  // Optional batch_metrics
  if ("batch_metrics" in doc) {
    const bm = doc.batch_metrics;
    if (!isPlainObject(bm)) {
      errors.push("batch_metrics: must be an object");
    } else {
      checkExtraKeys(bm, BATCH_METRICS_KEYS, "batch_metrics", errors);
      for (const intField of [
        "folios_processed",
        "strips_evaluated",
        "total_words",
        "moe_consensus_count",
        "needs_review_count",
        "gemini_input_tokens",
        "gemini_output_tokens",
      ]) {
        if (intField in bm && (!isInt(bm[intField]) || bm[intField] < 0)) {
          errors.push(`batch_metrics.${intField}: must be an integer >= 0`);
        }
      }
      if ("consensus_rate" in bm && !isUnitFloat(bm.consensus_rate)) {
        errors.push("batch_metrics.consensus_rate: must be a number in [0, 1]");
      }
      if ("gemini_model" in bm && bm.gemini_model !== null && typeof bm.gemini_model !== "string") {
        errors.push("batch_metrics.gemini_model: must be a string or null");
      }
      for (const numField of ["estimated_batch_cost_usd", "elapsed_seconds"]) {
        if (numField in bm && (!isNum(bm[numField]) || bm[numField] < 0)) {
          errors.push(`batch_metrics.${numField}: must be a number >= 0`);
        }
      }
    }
  }

  // Words
  const words = doc.words;
  if (!Array.isArray(words)) {
    errors.push("words: must be an array");
  } else {
    const seenIds = new Set();
    words.forEach((word, idx) => {
      const wpath = `words[${idx}]`;
      if (!isPlainObject(word)) {
        errors.push(`${wpath}: must be an object`);
        return;
      }
      checkExtraKeys(word, WORD_KEYS, wpath, errors);
      for (const req of [
        "id",
        "verse_ref",
        "canonical_word_ids",
        "diplomatic_text",
        "normalized_text",
        "relation",
        "scribe_hand",
        "regions",
        "provenance",
      ]) {
        if (!(req in word)) errors.push(`${wpath}: missing required property '${req}'`);
      }
      if (typeof word.id !== "string" || !ID_RE.test(word.id)) {
        errors.push(`${wpath}.id: must match '^[A-Za-z0-9._:-]+$'`);
      } else if (seenIds.has(word.id)) {
        errors.push(`${wpath}.id: duplicate word id '${word.id}'`);
      } else {
        seenIds.add(word.id);
      }
      if ("surface_id" in word) {
        if (typeof word.surface_id !== "string" || !ID_RE.test(word.surface_id)) {
          errors.push(`${wpath}.surface_id: must match '^[A-Za-z0-9._:-]+$'`);
        } else if (knownSurfaceIds.size > 0 && !knownSurfaceIds.has(word.surface_id)) {
          errors.push(`${wpath}.surface_id: unknown surface_id '${word.surface_id}'`);
        }
      }
      if (typeof word.verse_ref !== "string" || !word.verse_ref) {
        errors.push(`${wpath}.verse_ref: must be a non-empty string`);
      }
      if (!Array.isArray(word.canonical_word_ids)) {
        errors.push(`${wpath}.canonical_word_ids: must be an array`);
      } else {
        word.canonical_word_ids.forEach((cid, cIdx) => {
          if (typeof cid !== "string" || !MACULA_ID_RE.test(cid)) {
            errors.push(`${wpath}.canonical_word_ids[${cIdx}]: invalid MACULA BCVWW id '${cid}'`);
          }
        });
      }
      for (const f of ["diplomatic_text", "normalized_text"]) {
        if (typeof word[f] !== "string") errors.push(`${wpath}.${f}: must be a string`);
      }
      for (const optStr of ["lemma", "gloss_en", "strongs", "morphology", "notes"]) {
        if (optStr in word && word[optStr] !== null && typeof word[optStr] !== "string") {
          errors.push(`${wpath}.${optStr}: must be a string or null`);
        }
      }
      if (!VALID_RELATIONS.has(word.relation)) {
        errors.push(`${wpath}.relation: invalid value '${word.relation}'`);
      }
      if (!VALID_SCRIBE_HANDS.has(word.scribe_hand)) {
        errors.push(`${wpath}.scribe_hand: invalid value '${word.scribe_hand}'`);
      }

      if (!Array.isArray(word.regions)) {
        errors.push(`${wpath}.regions: must be an array`);
      } else {
        word.regions.forEach((reg, rIdx) => {
          const rpath = `${wpath}.regions[${rIdx}]`;
          if (!isPlainObject(reg)) {
            errors.push(`${rpath}: must be an object`);
            return;
          }
          checkExtraKeys(reg, REGION_KEYS, rpath, errors);
          if (reg.coord_space !== "normalized_0_1") {
            errors.push(`${rpath}.coord_space: must be 'normalized_0_1'`);
          }
          if (!Array.isArray(reg.polygon) || reg.polygon.length < 3) {
            errors.push(`${rpath}.polygon: must be an array of at least 3 [x, y] points`);
          } else {
            reg.polygon.forEach((pt, pIdx) => {
              if (!Array.isArray(pt) || pt.length !== 2 || !isUnitFloat(pt[0]) || !isUnitFloat(pt[1])) {
                errors.push(`${rpath}.polygon[${pIdx}]: must be [x, y] with values in [0, 1]`);
              }
            });
          }
          if (!Array.isArray(reg.bbox) || reg.bbox.length !== 4 || !reg.bbox.every(isUnitFloat)) {
            errors.push(`${rpath}.bbox: must be [x, y, w, h] with values in [0, 1]`);
          } else if (reg.bbox[0] + reg.bbox[2] > 1.0001 || reg.bbox[1] + reg.bbox[3] > 1.0001) {
            errors.push(`${rpath}.bbox: x+w and y+h must not exceed 1.0`);
          }
          for (const f of ["line_index", "column_index"]) {
            if (!isInt(reg[f]) || reg[f] < 0) {
              errors.push(`${rpath}.${f}: must be an integer >= 0`);
            }
          }
          if ("part_index" in reg && (!isInt(reg.part_index) || reg.part_index < 0)) {
            errors.push(`${rpath}.part_index: must be an integer >= 0`);
          }
          if ("surface_id" in reg) {
            if (typeof reg.surface_id !== "string" || !ID_RE.test(reg.surface_id)) {
              errors.push(`${rpath}.surface_id: must match '^[A-Za-z0-9._:-]+$'`);
            } else if (knownSurfaceIds.size > 0 && !knownSurfaceIds.has(reg.surface_id)) {
              errors.push(`${rpath}.surface_id: unknown surface_id '${reg.surface_id}'`);
            }
          }
        });
      }

      const prov = word.provenance;
      if (!isPlainObject(prov)) {
        errors.push(`${wpath}.provenance: must be an object`);
      } else {
        checkExtraKeys(prov, PROVENANCE_KEYS, `${wpath}.provenance`, errors);
        if (!VALID_METHODS.has(prov.method)) {
          errors.push(`${wpath}.provenance.method: invalid value '${prov.method}'`);
        }
        if (!isUnitFloat(prov.confidence)) {
          errors.push(`${wpath}.provenance.confidence: must be a number in [0, 1]`);
        }
        if (!VALID_STATUSES.has(prov.status)) {
          errors.push(`${wpath}.provenance.status: invalid value '${prov.status}'`);
        }
        if (!VALID_FLAG_REASONS.has(prov.flag_reason)) {
          errors.push(`${wpath}.provenance.flag_reason: invalid value '${prov.flag_reason}'`);
        }
        if ("reviewer" in prov && prov.reviewer !== null && typeof prov.reviewer !== "string") {
          errors.push(`${wpath}.provenance.reviewer: must be a string or null`);
        }
        if (typeof prov.updated_at !== "string" || !ISO_DATETIME_RE.test(prov.updated_at)) {
          errors.push(`${wpath}.provenance.updated_at: must be an ISO-8601 date-time string`);
        }
        if ("notes" in prov && prov.notes !== null && typeof prov.notes !== "string") {
          errors.push(`${wpath}.provenance.notes: must be a string or null`);
        }
        if ("experts" in prov) {
          const exp = prov.experts;
          const epath = `${wpath}.provenance.experts`;
          if (!isPlainObject(exp)) {
            errors.push(`${epath}: must be an object`);
          } else {
            checkExtraKeys(exp, EXPERTS_KEYS, epath, errors);
            if ("layout_snr" in exp && (!isNum(exp.layout_snr) || exp.layout_snr < 0 || exp.layout_snr > 100)) {
              errors.push(`${epath}.layout_snr: must be a number in [0, 100]`);
            }
            if ("aligner_score" in exp && !isUnitFloat(exp.aligner_score)) {
              errors.push(`${epath}.aligner_score: must be a number in [0, 1]`);
            }
            if ("aligner_method" in exp && (typeof exp.aligner_method !== "string" || !exp.aligner_method)) {
              errors.push(`${epath}.aligner_method: must be a non-empty string`);
            }
            if ("vlm_blind_text" in exp && exp.vlm_blind_text !== null && typeof exp.vlm_blind_text !== "string") {
              errors.push(`${epath}.vlm_blind_text: must be a string or null`);
            }
            if (
              "vlm_edit_distance" in exp &&
              exp.vlm_edit_distance !== null &&
              (!isInt(exp.vlm_edit_distance) || exp.vlm_edit_distance < 0)
            ) {
              errors.push(`${epath}.vlm_edit_distance: must be an integer >= 0 or null`);
            }
            if ("vlm_damage_flag" in exp && !isBool(exp.vlm_damage_flag)) {
              errors.push(`${epath}.vlm_damage_flag: must be a boolean`);
            }
            if ("judge_verdict" in exp && !VALID_JUDGE_VERDICTS.has(exp.judge_verdict)) {
              errors.push(`${epath}.judge_verdict: invalid value '${exp.judge_verdict}'`);
            }
            if ("judge_rationale" in exp && exp.judge_rationale !== null && typeof exp.judge_rationale !== "string") {
              errors.push(`${epath}.judge_rationale: must be a string or null`);
            }
            if ("consensus_tier" in exp && !VALID_CONSENSUS_TIERS.has(exp.consensus_tier)) {
              errors.push(`${epath}.consensus_tier: invalid value '${exp.consensus_tier}'`);
            }
          }
        }
      }
    });
  }

  return errors;
}

function fmtNum(val, decimals = 2) {
  let text = Number(val).toFixed(decimals);
  if (text.includes(".")) {
    text = text.replace(/0+$/, "").replace(/\.$/, "");
  }
  return text === "-0" || text === "" ? "0" : text;
}

function safeXmlId(raw) {
  let cleaned = String(raw).replace(/[^A-Za-z0-9._-]/g, "_");
  if (!cleaned || !/^[A-Za-z_]/.test(cleaned)) {
    cleaned = `w_${cleaned}`;
  }
  return cleaned;
}

function escapeXml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function escapeXmlAttr(str) {
  return escapeXml(str).replace(/"/g, "&quot;").replace(/'/g, "&apos;");
}

function resolveCanvasSource(surface) {
  return (
    surface.iiif_canvas ||
    surface.fallback_image_url ||
    `urn:spix:surface:${surface.surface_id}`
  );
}

function getSurfacesContext(doc) {
  const primarySurface = doc.surface;
  const rawSurfaces = doc.surfaces;
  let surfacesList;
  if (Array.isArray(rawSurfaces) && rawSurfaces.length > 0) {
    surfacesList = [...rawSurfaces];
    if (!surfacesList.some((s) => s.surface_id === primarySurface.surface_id)) {
      surfacesList.unshift(primarySurface);
    }
  } else {
    surfacesList = [primarySurface];
  }
  const surfaceMap = new Map();
  for (const s of surfacesList) {
    surfaceMap.set(s.surface_id, s);
  }
  if (!surfaceMap.has(primarySurface.surface_id)) {
    surfaceMap.set(primarySurface.surface_id, primarySurface);
  }
  return { primarySurface, surfacesList, surfaceMap };
}

function resolveWordSurfaceId(word, primarySurface) {
  if (word.surface_id) return String(word.surface_id);
  const regions = word.regions || [];
  if (regions.length > 0 && regions[0] && regions[0].surface_id) {
    return String(regions[0].surface_id);
  }
  return String(primarySurface.surface_id);
}

function resolveRegionSurfaceId(reg, word, primarySurface) {
  return String(reg.surface_id || word.surface_id || primarySurface.surface_id);
}

function buildRegionTarget(region, canvasSource, width, height) {
  const [x, y, w, h] = region.bbox;
  const pctVal = `xywh=percent:${fmtNum(x * 100, 4)},${fmtNum(y * 100, 4)},${fmtNum(
    w * 100,
    4
  )},${fmtNum(h * 100, 4)}`;
  const svgPoints = region.polygon
    .map((pt) => `${fmtNum(pt[0] * width, 2)},${fmtNum(pt[1] * height, 2)}`)
    .join(" ");
  const svgValue = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}"><polygon points="${svgPoints}"/></svg>`;

  return {
    type: "SpecificResource",
    source: canvasSource,
    selector: [
      {
        type: "FragmentSelector",
        conformsTo: "http://www.w3.org/TR/media-frags/",
        value: pctVal,
      },
      {
        type: "SvgSelector",
        value: svgValue,
      },
    ],
  };
}

/**
 * Export a `.spix.json` document to W3C Web Annotation Data Model (JSON-LD) targeting IIIF Canvases.
 * @param {object} doc
 * @param {string} [baseUri="https://scripturepixels.org"]
 * @returns {object}
 */
export function exportW3CWebAnnotation(doc, baseUri = "https://scripturepixels.org") {
  const base = String(baseUri).replace(/\/+$/, "");
  const { witness, words, document_id: docId } = doc;
  const { primarySurface, surfacesList, surfaceMap } = getSurfacesContext(doc);

  const items = words.map((word) => {
    const prov = word.provenance;
    const experts = isPlainObject(prov.experts) ? prov.experts : null;
    const bodies = [
      {
        type: "TextualBody",
        purpose: "transcribing",
        format: "text/plain",
        language: witness.language,
        value: word.diplomatic_text,
      },
    ];
    if (word.gloss_en) {
      bodies.push({
        type: "TextualBody",
        purpose: "commenting",
        format: "text/plain",
        language: "en",
        value: word.gloss_en,
      });
    }
    for (const cid of word.canonical_word_ids) {
      bodies.push({
        type: "SpecificResource",
        purpose: "identifying",
        source: `urn:macula:word:${cid}`,
      });
    }
    const structuredMeta = {
      id: word.id,
      verse_ref: word.verse_ref,
      canonical_word_ids: word.canonical_word_ids,
      normalized_text: word.normalized_text,
      lemma: word.lemma ?? null,
      gloss_en: word.gloss_en ?? null,
      strongs: word.strongs ?? null,
      morphology: word.morphology ?? null,
      relation: word.relation,
      scribe_hand: word.scribe_hand,
      status: prov.status,
      consensus_tier: experts ? experts.consensus_tier ?? null : null,
      provenance: prov,
      notes: word.notes ?? null,
    };
    if (surfacesList.length > 1 || word.surface_id) {
      structuredMeta.surface_id = resolveWordSurfaceId(word, primarySurface);
    }
    bodies.push({
      type: "TextualBody",
      purpose: "describing",
      format: "application/json",
      value: JSON.stringify(structuredMeta),
    });

    let target;
    if (word.regions.length === 0) {
      const wsurf =
        surfaceMap.get(resolveWordSurfaceId(word, primarySurface)) || primarySurface;
      target = { type: "SpecificResource", source: resolveCanvasSource(wsurf) };
    } else if (word.regions.length === 1) {
      const reg = word.regions[0];
      const rsurf =
        surfaceMap.get(resolveRegionSurfaceId(reg, word, primarySurface)) || primarySurface;
      target = buildRegionTarget(
        reg,
        resolveCanvasSource(rsurf),
        Math.trunc(rsurf.image_width),
        Math.trunc(rsurf.image_height)
      );
    } else {
      target = word.regions.map((reg) => {
        const rsurf =
          surfaceMap.get(resolveRegionSurfaceId(reg, word, primarySurface)) || primarySurface;
        return buildRegionTarget(
          reg,
          resolveCanvasSource(rsurf),
          Math.trunc(rsurf.image_width),
          Math.trunc(rsurf.image_height)
        );
      });
    }

    const anno = {
      id: `${base}/annotations/${docId}/word/${word.id}`,
      type: "Annotation",
      motivation: "supplementing",
      modified: prov.updated_at,
      generator: {
        type: "Software",
        name: `Scripture Pixels (${prov.method})`,
      },
      body: bodies,
      target,
    };
    if (prov.reviewer) {
      anno.creator = prov.reviewer;
    }
    return anno;
  });

  const labelText =
    surfacesList.length === 1
      ? `${witness.name} — ${primarySurface.folio} (${docId})`
      : `${witness.name} — ${surfacesList[0].folio} – ${
          surfacesList[surfacesList.length - 1].folio
        } (${surfacesList.length} folios) (${docId})`;

  const page = {
    "@context": [
      "http://iiif.io/api/presentation/3/context.json",
      "http://www.w3.org/ns/anno.jsonld",
    ],
    id: `${base}/annotations/${docId}.w3c.jsonld`,
    type: "AnnotationPage",
    label: { en: [labelText] },
    rights: LICENSE_URI_MAP[doc.license] || doc.license,
    items,
  };
  if (primarySurface.iiif_manifest) {
    page.partOf = { id: primarySurface.iiif_manifest, type: "Manifest" };
  }
  return page;
}

/**
 * Export a `.spix.json` document to Scripture Burrito / Clear-Bible Alignments compatible JSON.
 * @param {object} doc
 * @returns {object}
 */
export function exportScriptureBurrito(doc) {
  const { witness, words } = doc;
  const { primarySurface, surfacesList } = getSurfacesContext(doc);
  const sourceId = witness.tradition === "OT" ? "MACULA-OT" : "MACULA-NT";
  const canonicalIndex = {};

  const records = words.map((word) => {
    const prov = word.provenance;
    const experts = isPlainObject(prov.experts) ? prov.experts : null;
    for (const cid of word.canonical_word_ids) {
      if (!canonicalIndex[cid]) canonicalIndex[cid] = [];
      canonicalIndex[cid].push(word.id);
    }

    const recMeta = {
      id: word.id,
      verse_ref: word.verse_ref,
      origin: prov.method,
      status: prov.status,
      confidence: prov.confidence,
      relation: word.relation,
      scribe_hand: word.scribe_hand,
      flag_reason: prov.flag_reason ?? null,
      reviewer: prov.reviewer ?? null,
      updated_at: prov.updated_at,
    };
    if (experts !== null) {
      recMeta.consensus_tier = experts.consensus_tier;
      recMeta.experts = experts;
    }

    const targetEntry = {
      token_id: word.id,
      diplomatic_text: word.diplomatic_text,
      normalized_text: word.normalized_text,
      lemma: word.lemma ?? null,
      gloss_en: word.gloss_en ?? null,
      strongs: word.strongs ?? null,
      morphology: word.morphology ?? null,
      regions: word.regions,
      notes: word.notes ?? null,
    };
    if (surfacesList.length > 1 || word.surface_id) {
      targetEntry.surface_id = resolveWordSurfaceId(word, primarySurface);
    }

    return {
      meta: recMeta,
      source: [...word.canonical_word_ids],
      target: [targetEntry],
    };
  });

  const targetDocMeta = {
    witness_id: witness.witness_id,
    name: witness.name,
    shelfmark: witness.shelfmark,
    script: witness.script,
    date_range: witness.date_range,
    holding_institution: witness.holding_institution,
    surface_id: primarySurface.surface_id,
    folio: primarySurface.folio,
    iiif_manifest: primarySurface.iiif_manifest ?? null,
    iiif_canvas: primarySurface.iiif_canvas ?? null,
    iiif_image_service: primarySurface.iiif_image_service ?? null,
    fallback_image_url: primarySurface.fallback_image_url ?? null,
    image_width: primarySurface.image_width,
    image_height: primarySurface.image_height,
    sha256: primarySurface.sha256 ?? null,
  };
  if (Array.isArray(doc.surfaces) && doc.surfaces.length > 0) {
    targetDocMeta.surfaces = surfacesList.map((s) => ({
      surface_id: s.surface_id,
      folio: s.folio,
      iiif_manifest: s.iiif_manifest ?? null,
      iiif_canvas: s.iiif_canvas ?? null,
      iiif_image_service: s.iiif_image_service ?? null,
      fallback_image_url: s.fallback_image_url ?? null,
      image_width: s.image_width,
      image_height: s.image_height,
      sha256: s.sha256 ?? null,
    }));
  }

  const burritoMeta = {
    type: "manuscript-pixel-alignment",
    generated_at: doc.generated_at ?? null,
    generator: doc.generator ?? null,
    documents: {
      source: {
        id: sourceId,
        scheme: "BCVWW",
        tradition: witness.tradition,
        language: witness.language,
      },
      target: targetDocMeta,
    },
  };
  if (isPlainObject(doc.batch_metrics)) {
    burritoMeta.batch_metrics = doc.batch_metrics;
  }

  return {
    format: "scripture-burrito-alignment",
    version: "1.0",
    spix_schema_version: doc.schema_version,
    document_id: doc.document_id,
    license: doc.license,
    copyright_note: primarySurface.copyright_note,
    meta: burritoMeta,
    records,
    canonical_index: canonicalIndex,
  };
}

/**
 * Export a `.spix.json` document to TEI P5 XML (<facsimile>/<surface>/<zone> + @facs).
 * @param {object} doc
 * @returns {string}
 */
export function exportTeiXml(doc) {
  const { witness, words } = doc;
  const { primarySurface, surfacesList, surfaceMap } = getSurfacesContext(doc);
  const docXmlId = safeXmlId(doc.document_id);
  const licenseUri = LICENSE_URI_MAP[doc.license] || doc.license;

  const titleStr =
    surfacesList.length === 1
      ? `${witness.name} — ${primarySurface.folio}`
      : `${witness.name} — ${surfacesList[0].folio}–${
          surfacesList[surfacesList.length - 1].folio
        } (${surfacesList.length} folios)`;

  const lines = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    `<TEI xmlns="http://www.tei-c.org/ns/1.0" xml:id="${escapeXmlAttr(docXmlId)}">`,
    "  <teiHeader>",
    "    <fileDesc>",
    "      <titleStmt>",
    `        <title>${escapeXml(titleStr)}</title>`,
    "      </titleStmt>",
    "      <publicationStmt>",
    "        <availability>",
    `          <licence target="${escapeXmlAttr(licenseUri)}">${escapeXml(doc.license)}</licence>`,
    `          <p>${escapeXml(primarySurface.copyright_note)}</p>`,
    "        </availability>",
    "      </publicationStmt>",
  ];

  const bm = isPlainObject(doc.batch_metrics) ? doc.batch_metrics : null;
  if (bm !== null) {
    const bmParts = [];
    for (const k of [
      "folios_processed",
      "strips_evaluated",
      "total_words",
      "moe_consensus_count",
      "needs_review_count",
    ]) {
      if (k in bm && bm[k] !== undefined) {
        bmParts.push(`${k}=${bm[k]}`);
      }
    }
    if ("consensus_rate" in bm && bm.consensus_rate !== undefined) {
      bmParts.push(`consensus_rate=${fmtNum(bm.consensus_rate, 4)}`);
    }
    if (bm.gemini_model) {
      bmParts.push(`gemini_model=${bm.gemini_model}`);
    }
    if ("estimated_batch_cost_usd" in bm && bm.estimated_batch_cost_usd !== undefined) {
      bmParts.push(`estimated_batch_cost_usd=${fmtNum(bm.estimated_batch_cost_usd, 4)}`);
    }
    if (bmParts.length > 0) {
      lines.push("      <notesStmt>");
      lines.push(`        <note type="batch_metrics">${escapeXml(bmParts.join("; "))}</note>`);
      lines.push("      </notesStmt>");
    }
  }

  lines.push(
    "      <sourceDesc>",
    "        <msDesc>",
    "          <msIdentifier>",
    `            <institution>${escapeXml(witness.holding_institution)}</institution>`,
    `            <idno>${escapeXml(witness.shelfmark)}</idno>`,
    `            <msName>${escapeXml(witness.name)}</msName>`,
    "          </msIdentifier>",
    "          <history>",
    "            <origin>",
    `              <origDate>${escapeXml(witness.date_range)}</origDate>`,
    "            </origin>",
    "          </history>",
    "        </msDesc>",
    "      </sourceDesc>",
    "    </fileDesc>",
    "    <encodingDesc>",
    "      <appInfo>",
    `        <application ident="scripture-pixels" version="${escapeXmlAttr(doc.schema_version)}">`,
    "          <label>Scripture Pixels Exporter</label>",
    "        </application>",
    "      </appInfo>",
    "    </encodingDesc>",
    "  </teiHeader>",
    "  <facsimile>"
  );

  const wordZoneIds = new Map();
  const zonesBySurface = new Map();
  for (const s of surfacesList) {
    zonesBySurface.set(s.surface_id, []);
  }

  for (const word of words) {
    const widSafe = safeXmlId(word.id);
    const zids = [];
    word.regions.forEach((reg, rIdx) => {
      const zid = `zone_${widSafe}_${rIdx}`;
      zids.push(zid);
      const regSid = resolveRegionSurfaceId(reg, word, primarySurface);
      const regSurf = surfaceMap.get(regSid) || primarySurface;
      const wPx = Math.trunc(regSurf.image_width);
      const hPx = Math.trunc(regSurf.image_height);
      const [x, y, w, h] = reg.bbox;
      const ulx = Math.round(x * wPx);
      const uly = Math.round(y * hPx);
      const lrx = Math.round((x + w) * wPx);
      const lry = Math.round((y + h) * hPx);
      const pts = reg.polygon
        .map((pt) => `${fmtNum(pt[0] * wPx, 2)},${fmtNum(pt[1] * hPx, 2)}`)
        .join(" ");
      const zoneXml = `      <zone xml:id="${escapeXmlAttr(zid)}" ulx="${ulx}" uly="${uly}" lrx="${lrx}" lry="${lry}" points="${escapeXmlAttr(
        pts
      )}" n="col:${reg.column_index};line:${reg.line_index}"/>`;
      if (!zonesBySurface.has(regSurf.surface_id)) {
        zonesBySurface.set(regSurf.surface_id, []);
      }
      zonesBySurface.get(regSurf.surface_id).push(zoneXml);
    });
    wordZoneIds.set(word.id, zids);
  }

  for (const surf of surfacesList) {
    const sWidth = Math.trunc(surf.image_width);
    const sHeight = Math.trunc(surf.image_height);
    const surfXmlId = safeXmlId(surf.surface_id);
    const graphicUrl =
      surf.iiif_image_service || surf.fallback_image_url || resolveCanvasSource(surf);
    const surfAttrs = [
      `xml:id="${escapeXmlAttr(surfXmlId)}"`,
      'ulx="0"',
      'uly="0"',
      `lrx="${sWidth}"`,
      `lry="${sHeight}"`,
      `n="${escapeXmlAttr(surf.folio)}"`,
    ];
    if (surf.iiif_canvas) {
      surfAttrs.push(`corresp="${escapeXmlAttr(surf.iiif_canvas)}"`);
    }
    lines.push(`    <surface ${surfAttrs.join(" ")}>`);
    lines.push(
      `      <graphic url="${escapeXmlAttr(graphicUrl)}" width="${sWidth}px" height="${sHeight}px"/>`
    );
    for (const zLine of zonesBySurface.get(surf.surface_id) || []) {
      lines.push(zLine);
    }
    lines.push("    </surface>");
  }

  lines.push("  </facsimile>");

  const verseGroups = [];
  for (const word of words) {
    const vref = word.verse_ref;
    if (verseGroups.length > 0 && verseGroups[verseGroups.length - 1][0] === vref) {
      verseGroups[verseGroups.length - 1][1].push(word);
    } else {
      verseGroups.push([vref, [word]]);
    }
  }

  lines.push(`  <text xml:lang="${escapeXmlAttr(witness.language)}">`);
  lines.push("    <body>");

  const glossNotes = [];
  const expertNotes = [];
  let currentSurfaceId = null;
  const multiSurface = surfacesList.length > 1;

  for (const [vref, groupWords] of verseGroups) {
    const firstSid = resolveWordSurfaceId(groupWords[0], primarySurface);
    if (multiSurface && firstSid !== currentSurfaceId) {
      const wsurf = surfaceMap.get(firstSid) || primarySurface;
      lines.push(
        `      <pb facs="#${escapeXmlAttr(safeXmlId(wsurf.surface_id))}" n="${escapeXmlAttr(
          wsurf.folio
        )}"/>`
      );
      currentSurfaceId = firstSid;
    }

    lines.push(`      <ab type="verse" n="${escapeXmlAttr(vref)}">`);
    for (const word of groupWords) {
      const wsid = resolveWordSurfaceId(word, primarySurface);
      if (multiSurface && wsid !== currentSurfaceId) {
        const wsurf = surfaceMap.get(wsid) || primarySurface;
        lines.push(
          `        <pb facs="#${escapeXmlAttr(safeXmlId(wsurf.surface_id))}" n="${escapeXmlAttr(
            wsurf.folio
          )}"/>`
        );
        currentSurfaceId = wsid;
      }

      const widSafe = safeXmlId(word.id);
      const prov = word.provenance;
      const experts = isPlainObject(prov.experts) ? prov.experts : null;
      const zids = wordZoneIds.get(word.id) || [];
      const wAttrs = [`xml:id="${escapeXmlAttr(widSafe)}"`];
      if (zids.length > 0) {
        wAttrs.push(`facs="${zids.map((z) => `#${z}`).join(" ")}"`);
      }
      if (word.canonical_word_ids.length > 0) {
        const corresp = word.canonical_word_ids.map((cid) => `macula:${cid}`).join(" ");
        wAttrs.push(`corresp="${escapeXmlAttr(corresp)}"`);
      }
      if (word.lemma) {
        wAttrs.push(`lemma="${escapeXmlAttr(word.lemma)}"`);
      }
      if (word.strongs) {
        wAttrs.push(`lemmaRef="strongs:${escapeXmlAttr(word.strongs)}"`);
      }
      if (word.morphology) {
        wAttrs.push(`msd="${escapeXmlAttr(word.morphology)}"`);
      }
      if (word.normalized_text) {
        wAttrs.push(`norm="${escapeXmlAttr(word.normalized_text)}"`);
      }
      wAttrs.push(`type="${escapeXmlAttr(word.relation)}"`);
      wAttrs.push(`hand="#${escapeXmlAttr(word.scribe_hand)}"`);
      wAttrs.push(`cert="${fmtNum(prov.confidence, 4)}"`);
      const anaTokens = [
        `#rel-${word.relation}`,
        `#hand-${word.scribe_hand}`,
        `#status-${prov.status}`,
      ];
      if (prov.flag_reason) {
        anaTokens.push(`#flag-${prov.flag_reason}`);
      }
      if (experts) {
        if (experts.consensus_tier) {
          anaTokens.push(`#tier-${experts.consensus_tier}`);
        }
        if (experts.judge_verdict) {
          anaTokens.push(`#verdict-${experts.judge_verdict}`);
        }
      }
      wAttrs.push(`ana="${escapeXmlAttr(anaTokens.join(" "))}"`);
      if (prov.reviewer) {
        wAttrs.push(`resp="${escapeXmlAttr(prov.reviewer)}"`);
      }

      const diplo = escapeXml(word.diplomatic_text);
      let inner;
      if (word.relation === "nomen_sacrum" && diplo) {
        inner = `<abbr type="nomSac">${diplo}</abbr>`;
      } else if (word.relation === "lacuna" && !diplo) {
        inner = '<gap reason="lacuna"/>';
      } else if (word.relation === "omission" && !diplo) {
        inner = '<gap reason="omission"/>';
      } else {
        inner = diplo;
      }

      lines.push(`        <w ${wAttrs.join(" ")}>${inner}</w>`);
      if (word.gloss_en) {
        glossNotes.push([widSafe, word.gloss_en]);
      }

      if (experts !== null) {
        const eparts = [];
        if (experts.consensus_tier) {
          eparts.push(`tier=${experts.consensus_tier}`);
        }
        if (experts.aligner_method) {
          eparts.push(`aligner=${experts.aligner_method}`);
        }
        if (experts.aligner_score !== undefined && experts.aligner_score !== null) {
          eparts.push(`aligner_score=${fmtNum(experts.aligner_score, 4)}`);
        }
        if (experts.layout_snr !== undefined && experts.layout_snr !== null) {
          eparts.push(`layout_snr=${fmtNum(experts.layout_snr, 4)}`);
        }
        if (experts.vlm_blind_text !== undefined && experts.vlm_blind_text !== null) {
          eparts.push(`vlm=${experts.vlm_blind_text}`);
        }
        if (experts.vlm_edit_distance !== undefined && experts.vlm_edit_distance !== null) {
          eparts.push(`edit_dist=${experts.vlm_edit_distance}`);
        }
        if ("vlm_damage_flag" in experts) {
          eparts.push(`damage=${experts.vlm_damage_flag ? "true" : "false"}`);
        }
        if (experts.judge_verdict) {
          eparts.push(`verdict=${experts.judge_verdict}`);
        }
        if (experts.judge_rationale) {
          eparts.push(`rationale=${experts.judge_rationale}`);
        }
        if (eparts.length > 0) {
          expertNotes.push([widSafe, experts.consensus_tier || null, eparts.join("; ")]);
        }
      }
    }
    lines.push("      </ab>");
  }

  lines.push("    </body>");
  lines.push("  </text>");

  if (glossNotes.length > 0 || expertNotes.length > 0) {
    lines.push("  <standOff>");
    if (glossNotes.length > 0) {
      lines.push('    <listAnnotation type="glosses">');
      for (const [widSafe, gloss] of glossNotes) {
        lines.push(
          `      <note target="#${escapeXmlAttr(widSafe)}" xml:lang="en">${escapeXml(gloss)}</note>`
        );
      }
      lines.push("    </listAnnotation>");
    }
    if (expertNotes.length > 0) {
      lines.push('    <listAnnotation type="moe-experts">');
      for (const [widSafe, tier, summary] of expertNotes) {
        const subtypeAttr = tier ? ` subtype="${escapeXmlAttr(tier)}"` : "";
        lines.push(
          `      <note target="#${escapeXmlAttr(widSafe)}" type="moe-expert"${subtypeAttr}>${escapeXml(
            summary
          )}</note>`
        );
      }
      lines.push("    </listAnnotation>");
    }
    lines.push("  </standOff>");
  }

  lines.push("</TEI>");
  return lines.join("\n") + "\n";
}

/**
 * Convenience wrapper returning all three standards as both objects and formatted strings.
 * @param {object} doc
 * @param {string} [baseUri="https://scripturepixels.org"]
 */
export function exportAll(doc, baseUri = "https://scripturepixels.org") {
  const w3c = exportW3CWebAnnotation(doc, baseUri);
  const burrito = exportScriptureBurrito(doc);
  const teiText = exportTeiXml(doc);
  return {
    w3c,
    burrito,
    tei: teiText,
    w3cText: JSON.stringify(w3c, null, 2) + "\n",
    burritoText: JSON.stringify(burrito, null, 2) + "\n",
    teiText,
  };
}

/**
 * Trigger a browser file download for an exported standard string.
 * @param {string} filename
 * @param {string} content
 * @param {string} [mimeType="application/octet-stream"]
 */
export function downloadExport(filename, content, mimeType = "application/octet-stream") {
  if (typeof document === "undefined" || typeof Blob === "undefined") {
    throw new Error("downloadExport() can only be called in a browser environment");
  }
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
