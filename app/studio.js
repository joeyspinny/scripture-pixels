/* ==========================================================================
   Scripture Pixels Studio — Interactive Canvas, MoE Consensus & Exception Queue
   ========================================================================== */

(function () {
  'use strict';

  const STORAGE_KEY = 'spix_studio_edits_v1';
  const HINT_KEY = 'spix_studio_hint_dismissed_v1';

  const FLAG_REASONS = [
    { value: 'lacuna', label: 'Lacuna / Missing parchment' },
    { value: 'damage', label: 'Ink damage / Illegible' },
    { value: 'variant_omission', label: 'Textual omission in witness' },
    { value: 'unclear_ink', label: 'Uncertain word boundary' },
    { value: 'other', label: 'Other paleographic issue' }
  ];

  const SCRIBE_HANDS = [
    { value: 'original', label: 'Original scribe' },
    { value: 'corrector_1', label: 'Corrector 1' },
    { value: 'corrector_2', label: 'Corrector 2' },
    { value: 'marginalia', label: 'Marginalia' },
    { value: 'unknown', label: 'Unknown' }
  ];

  const RELATIONS = [
    { value: 'exact', label: 'Exact match' },
    { value: 'nomen_sacrum', label: 'Nomen sacrum' },
    { value: 'orthographic', label: 'Orthographic variant' },
    { value: 'variant', label: 'Textual variant' },
    { value: 'ketiv_qere', label: 'Ketiv / Qere' },
    { value: 'addition', label: 'Witness addition' },
    { value: 'omission', label: 'Witness omission' },
    { value: 'lacuna', label: 'Lacuna' }
  ];

  const STATUS_LABELS = {
    human_verified: 'Human verified',
    moe_consensus: 'MoE consensus',
    needs_review: 'Needs review',
    auto_aligned: 'Auto-aligned',
    approximate: 'Approximate',
    flagged_unmatchable: 'Flagged'
  };

  const TIER_LABELS = {
    tier1_consensus: 'Tier 1 Consensus',
    tier2_anomaly: 'Tier 2 Anomaly',
    tier3_philological: 'Tier 3 Philological'
  };

  const JUDGE_VERDICT_LABELS = {
    clean_match: 'Clean match',
    boundary_shift: 'Boundary shift',
    orthographic: 'Orthographic variant',
    nomen_sacrum: 'Nomen sacrum',
    variant_or_omission: 'Variant or omission',
    stain_uncertain: 'Stain / damaged ink',
    marginalia_insertion: 'Marginalia insertion'
  };

  const EXCEPTION_STATUSES = new Set(['needs_review', 'approximate', 'auto_aligned']);

  // --------------------------------------------------------------------------
  // State
  // --------------------------------------------------------------------------

  const state = {
    witnesses: [],         // Array of { doc, originalDoc, imageUrl, surfaceImages, defaultFocusBbox, surfaceFocusBboxes, passageLabel }
    witnessIdx: 0,
    activeSurfaceId: null,
    selectedWordId: null,
    hoveredWordId: null,
    overlayMode: 'all',    // 'all' | 'verse' | 'word' | 'off'
    queueFilter: 'all',    // 'all' | 'exceptions'
    searchQuery: '',
    railDirty: true,

    // Camera (image pixel -> viewport CSS transform)
    cam: { x: 0, y: 0, scale: 1 },
    imgWidth: 1000,
    imgHeight: 1000,
    isPanning: false,
    panStart: { x: 0, y: 0, camX: 0, camY: 0, downWordId: null },
    panMoved: false,

    // Mode inside inspector
    mode: 'inspect',       // 'inspect' | 'edit' | 'flag'
    editDraft: null,       // Deep clone of active word while editing
    activeRegionIdx: 0,
    dragVertex: null,      // { regionIdx, vertexIdx } or { regionIdx, moveAll: true, startNorm, origPoly }

    // Flag draft
    flagReason: 'lacuna',
    flagNote: '',

    // Batch undo
    lastBatchUndo: null,

    // Export drawer
    exportFormat: 'w3c',   // 'w3c' | 'burrito' | 'tei' | 'patch'
    toastTimer: null,
    focusRafId: null
  };

  // --------------------------------------------------------------------------
  // DOM References
  // --------------------------------------------------------------------------

  const els = {};

  function cacheDom() {
    els.witnessSelect = document.getElementById('witnessSelect');
    els.progressJumpBtn = document.getElementById('progressJumpBtn');
    els.progressFill = document.getElementById('progressFill');
    els.progressLabel = document.getElementById('progressLabel');
    els.openExportBtn = document.getElementById('openExportBtn');
    els.editsBadgeDot = document.getElementById('editsBadgeDot');
    els.openGuideBtn = document.getElementById('openGuideBtn');

    els.canvasStage = document.getElementById('canvasStage');
    els.canvasViewport = document.getElementById('canvasViewport');
    els.canvasTransform = document.getElementById('canvasTransform');
    els.manuscriptFrame = document.getElementById('manuscriptFrame');
    els.manuscriptImg = document.getElementById('manuscriptImg');
    els.polygonLayer = document.getElementById('polygonLayer');

    els.captionFolio = document.getElementById('captionFolio');
    els.captionMeta = document.getElementById('captionMeta');
    els.canvasHintCue = document.getElementById('canvasHintCue');
    els.dismissHintBtn = document.getElementById('dismissHintBtn');
    els.canvasEditBar = document.getElementById('canvasEditBar');
    els.addRegionBtn = document.getElementById('addRegionBtn');

    els.zoomOutBtn = document.getElementById('zoomOutBtn');
    els.zoomInBtn = document.getElementById('zoomInBtn');
    els.zoomFitBtn = document.getElementById('zoomFitBtn');
    els.zoomFocusBtn = document.getElementById('zoomFocusBtn');
    els.zoomReadout = document.getElementById('zoomReadout');

    els.sideRail = document.getElementById('sideRail');
    els.filterAllBtn = document.getElementById('filterAllBtn');
    els.filterExceptionsBtn = document.getElementById('filterExceptionsBtn');
    els.exceptionsCount = document.getElementById('exceptionsCount');
    els.bookNavBar = document.getElementById('bookNavBar');
    els.chapterPills = document.getElementById('chapterPills');
    els.folioSelectWrap = document.getElementById('folioSelectWrap');
    els.folioSelect = document.getElementById('folioSelect');
    els.wordSearchInput = document.getElementById('wordSearchInput');
    els.searchClearBtn = document.getElementById('searchClearBtn');
    els.readingScroll = document.getElementById('readingScroll');
    els.inspectorScroll = document.getElementById('inspectorScroll');
    els.footerSessionHint = document.getElementById('footerSessionHint');
    els.prevExceptionBtn = document.getElementById('prevExceptionBtn');
    els.nextExceptionBtn = document.getElementById('nextExceptionBtn');

    els.exportBackdrop = document.getElementById('exportBackdrop');
    els.closeExportBtn = document.getElementById('closeExportBtn');
    els.exportDrawerSubtitle = document.getElementById('exportDrawerSubtitle');
    els.exportFormatNote = document.getElementById('exportFormatNote');
    els.exportSizeBadge = document.getElementById('exportSizeBadge');
    els.exportCodeOutput = document.getElementById('exportCodeOutput');
    els.copyExportBtn = document.getElementById('copyExportBtn');
    els.downloadExportBtn = document.getElementById('downloadExportBtn');
    els.resetSessionBtn = document.getElementById('resetSessionBtn');

    els.guideBackdrop = document.getElementById('guideBackdrop');
    els.closeGuideBtn = document.getElementById('closeGuideBtn');
    els.studioToast = document.getElementById('studioToast');
  }

  // --------------------------------------------------------------------------
  // Utilities
  // --------------------------------------------------------------------------

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function clamp01(n) {
    return Math.max(0, Math.min(1, Number(n) || 0));
  }

  function round4(n) {
    return Math.round(n * 10000) / 10000;
  }

  function computeBBox(polygon) {
    if (!polygon || !polygon.length) return [0, 0, 0, 0];
    let minX = 1, minY = 1, maxX = 0, maxY = 0;
    for (const pt of polygon) {
      if (pt[0] < minX) minX = pt[0];
      if (pt[1] < minY) minY = pt[1];
      if (pt[0] > maxX) maxX = pt[0];
      if (pt[1] > maxY) maxY = pt[1];
    }
    return [
      round4(clamp01(minX)),
      round4(clamp01(minY)),
      round4(clamp01(maxX - minX)),
      round4(clamp01(maxY - minY))
    ];
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function currentWitness() {
    return state.witnesses[state.witnessIdx] || null;
  }

  function currentDoc() {
    const w = currentWitness();
    return w ? w.doc : null;
  }

  function isRtlWitness(doc) {
    if (!doc || !doc.witness) return false;
    if (doc.witness.reading_direction) {
      return doc.witness.reading_direction === 'rtl';
    }
    return doc.witness.language === 'hbo' || doc.witness.language === 'arc';
  }

  function scriptClass(doc) {
    if (!doc || !doc.witness) return '';
    if (doc.witness.language === 'hbo' || doc.witness.language === 'arc') return 'script-hebrew';
    if (doc.witness.language === 'grc') return 'script-greek';
    return '';
  }

  function isExceptionWord(word) {
    return !!(word && word.provenance && EXCEPTION_STATUSES.has(word.provenance.status));
  }

  function getActiveWord() {
    const doc = currentDoc();
    if (!doc || !state.selectedWordId) return null;
    return doc.words.find(w => w.id === state.selectedWordId) || null;
  }

  function parseChapterInfo(verseRef) {
    if (!verseRef) return { book: '', chapter: null, verse: null };
    const s = String(verseRef).trim();
    const m = s.match(/^(.*?)\s+(\d+):(\d+)/);
    if (m) return { book: m[1], chapter: Number(m[2]), verse: Number(m[3]) };
    const m2 = s.match(/^(\d+):(\d+)/);
    if (m2) return { book: '', chapter: Number(m2[1]), verse: Number(m2[2]) };
    return { book: s, chapter: null, verse: null };
  }

  function getSurfaces(doc) {
    if (!doc) return [];
    if (Array.isArray(doc.surfaces) && doc.surfaces.length) return doc.surfaces;
    return doc.surface ? [doc.surface] : [];
  }

  function getSurfaceById(doc, surfaceId) {
    const surfaces = getSurfaces(doc);
    if (!surfaces.length) return null;
    if (!surfaceId) return doc.surface || surfaces[0];
    return surfaces.find(s => s.surface_id === surfaceId) || doc.surface || surfaces[0];
  }

  function getWordSurfaceId(doc, word) {
    if (!doc) return null;
    if (word && Array.isArray(word.regions) && word.regions.length) {
      const rWithSurf = word.regions.find(r => r && r.surface_id);
      if (rWithSurf) return rWithSurf.surface_id;
    }
    if (word && word.surface_id) return word.surface_id;
    return doc.surface ? doc.surface.surface_id : null;
  }

  function getRegionsForSurface(doc, word, surfaceId) {
    const regions = word && Array.isArray(word.regions) ? word.regions : [];
    const primarySid = doc && doc.surface ? doc.surface.surface_id : null;
    if (!surfaceId) return regions;
    return regions.filter(r => (r.surface_id || primarySid) === surfaceId);
  }

  function getSurfaceImageUrl(entry, surface) {
    if (!entry || !surface) return '';
    const sid = surface.surface_id;
    if (entry.surfaceImages && sid && entry.surfaceImages[sid]) {
      return entry.surfaceImages[sid];
    }
    if (surface.fallback_image_url) return surface.fallback_image_url;
    return entry.imageUrl || '';
  }

  function showToast(msg, opts = {}) {
    if (!els.studioToast) return;
    clearTimeout(state.toastTimer);
    els.studioToast.innerHTML = '';

    const msgSpan = document.createElement('span');
    msgSpan.className = 'toast-msg';
    msgSpan.textContent = msg;
    els.studioToast.appendChild(msgSpan);

    if (typeof opts.onUndo === 'function') {
      els.studioToast.classList.add('has-action');
      const undoBtn = document.createElement('button');
      undoBtn.type = 'button';
      undoBtn.className = 'toast-undo-btn';
      undoBtn.textContent = opts.undoLabel || 'Undo';
      undoBtn.addEventListener('click', () => {
        els.studioToast.classList.remove('is-visible', 'has-action');
        clearTimeout(state.toastTimer);
        opts.onUndo();
      });
      els.studioToast.appendChild(undoBtn);
    } else {
      els.studioToast.classList.remove('has-action');
    }

    els.studioToast.classList.add('is-visible');
    const duration = typeof opts.onUndo === 'function' ? 5200 : 2400;
    state.toastTimer = setTimeout(() => {
      els.studioToast.classList.remove('is-visible', 'has-action');
    }, duration);
  }

  // --------------------------------------------------------------------------
  // Persistence (localStorage)
  // --------------------------------------------------------------------------

  function loadStoredEdits() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch (_) {
      return {};
    }
  }

  function saveWordEdit(docId, word) {
    try {
      const all = loadStoredEdits();
      if (!all[docId]) all[docId] = {};
      all[docId][word.id] = {
        regions: word.regions,
        scribe_hand: word.scribe_hand,
        relation: word.relation,
        notes: word.notes || null,
        provenance: word.provenance
      };
      localStorage.setItem(STORAGE_KEY, JSON.stringify(all));
    } catch (_) {
      // Ignore storage quota issues gracefully
    }
  }

  function saveBatchWordEdits(docId, words) {
    try {
      const all = loadStoredEdits();
      if (!all[docId]) all[docId] = {};
      for (const word of words) {
        all[docId][word.id] = {
          regions: word.regions,
          scribe_hand: word.scribe_hand,
          relation: word.relation,
          notes: word.notes || null,
          provenance: word.provenance
        };
      }
      localStorage.setItem(STORAGE_KEY, JSON.stringify(all));
    } catch (_) {
      // Ignore storage quota issues gracefully
    }
  }

  function applyStoredEditsToWitness(witnessEntry) {
    const all = loadStoredEdits();
    const docEdits = all[witnessEntry.doc.document_id];
    if (!docEdits) return;
    for (const word of witnessEntry.doc.words) {
      const patch = docEdits[word.id];
      if (patch) {
        if (Array.isArray(patch.regions)) word.regions = clone(patch.regions);
        if (patch.scribe_hand) word.scribe_hand = patch.scribe_hand;
        if (patch.relation) word.relation = patch.relation;
        if (patch.notes !== undefined) word.notes = patch.notes;
        if (patch.provenance) word.provenance = clone(patch.provenance);
      }
    }
  }

  function countSessionEdits(witnessEntry) {
    if (!witnessEntry) return 0;
    const origMap = new Map(witnessEntry.originalDoc.words.map(w => [w.id, w]));
    let changed = 0;
    for (const w of witnessEntry.doc.words) {
      const o = origMap.get(w.id);
      if (!o) continue;
      if (
        JSON.stringify(w.regions) !== JSON.stringify(o.regions) ||
        w.scribe_hand !== o.scribe_hand ||
        w.relation !== o.relation ||
        (w.notes || null) !== (o.notes || null) ||
        w.provenance.status !== o.provenance.status ||
        (w.provenance.flag_reason || null) !== (o.provenance.flag_reason || null)
      ) {
        changed += 1;
      }
    }
    return changed;
  }

  // --------------------------------------------------------------------------
  // Data Loading & Surface Switching
  // --------------------------------------------------------------------------

  function hydrateBundle(bundle) {
    const rawItems = (bundle && Array.isArray(bundle.witnesses)) ? bundle.witnesses : [];

    state.witnesses = rawItems.map(item => {
      const rawDoc = item.doc || item.spix;
      const doc = clone(rawDoc);
      const originalDoc = clone(rawDoc);
      const imageUrl =
        item.imageDataUri ||
        item.image_rel ||
        item.imagePath ||
        (doc.surface && doc.surface.fallback_image_url) ||
        '';
      const surfaceImages = Object.assign({}, item.surfaceImages || {});
      if (Array.isArray(item.surfaces_web)) {
        for (const sw of item.surfaces_web) {
          if (sw && sw.surface_id && !surfaceImages[sw.surface_id]) {
            const rel = sw.web_image_rel || sw.image_path || sw.web_image_path;
            if (rel) surfaceImages[sw.surface_id] = rel;
          }
        }
      }
      if (doc.surface && doc.surface.surface_id && !surfaceImages[doc.surface.surface_id] && imageUrl) {
        surfaceImages[doc.surface.surface_id] = imageUrl;
      }
      const entry = {
        doc,
        originalDoc,
        imageUrl,
        surfaceImages,
        defaultFocusBbox: item.default_focus_bbox || null,
        surfaceFocusBboxes: item.surface_focus_bboxes || null,
        passageLabel: item.passage_label || null
      };
      applyStoredEditsToWitness(entry);
      return entry;
    });

    populateWitnessSelector();

    if (state.witnesses.length > 0) {
      let initialIdx = 0;
      try {
        const params = new URLSearchParams(window.location.search);
        const wParam = (params.get('witness') || '').trim().toLowerCase();
        if (wParam) {
          const found = state.witnesses.findIndex(e => {
            const wid = (e.doc.witness.witness_id || '').toLowerCase();
            const wname = (e.doc.witness.name || '').toLowerCase();
            const plab = (e.passageLabel || '').toLowerCase();
            return wid === wParam || wid.includes(wParam) || wname.includes(wParam) || plab.includes(wParam);
          });
          if (found >= 0) initialIdx = found;
        }
      } catch (_) {}
      selectWitness(initialIdx, { initial: true });
    } else {
      els.captionFolio.textContent = 'No manuscript data loaded';
      els.readingScroll.innerHTML = '<div class="reading-empty">Run app/build_standalone.py or provide studio_bundle.json.</div>';
      els.inspectorScroll.innerHTML = '<div class="inspector-empty">No witness data available.</div>';
    }
  }

  async function initData() {
    if (window.SCRIPTURE_PIXELS_BUNDLE && Array.isArray(window.SCRIPTURE_PIXELS_BUNDLE.witnesses)) {
      hydrateBundle(window.SCRIPTURE_PIXELS_BUNDLE);
      return;
    }

    try {
      els.captionFolio.textContent = 'Loading manuscript bundle…';
      const resp = await fetch('studio_bundle.json');
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const bundle = await resp.json();
      hydrateBundle(bundle);
    } catch (_) {
      hydrateBundle({ witnesses: [] });
    }
  }

  function formatWitnessOptionLabel(entry) {
    const w = entry.doc.witness || {};
    const verses = [...new Set(entry.doc.words.map(x => x.verse_ref))];
    const dirTag = isRtlWitness(entry.doc) ? 'RTL' : 'LTR';
    const rawName = String(w.name || w.witness_id || 'Witness');
    const shortInst = rawName.split('—')[0].trim();
    const range = entry.passageLabel || (verses.length > 1 ? `${verses[0]}–${verses[verses.length - 1].split(' ').pop()}` : (verses[0] || ''));
    const cleanRange = range.replace(/\s*\(Complete Book,\s*/i, ' (');
    return `${shortInst} · ${cleanRange} (${w.tradition || ''}, ${dirTag})`;
  }

  function populateWitnessSelector() {
    els.witnessSelect.innerHTML = '';
    state.witnesses.forEach((entry, idx) => {
      const opt = document.createElement('option');
      opt.value = String(idx);
      opt.textContent = formatWitnessOptionLabel(entry);
      els.witnessSelect.appendChild(opt);
    });
  }

  function switchActiveSurface(surfaceId) {
    const entry = currentWitness();
    const doc = entry ? entry.doc : null;
    if (!doc) return false;
    const surf = getSurfaceById(doc, surfaceId);
    if (!surf) return false;

    const changed = state.activeSurfaceId !== surf.surface_id;
    state.activeSurfaceId = surf.surface_id;
    state.imgWidth = surf.image_width || 1400;
    state.imgHeight = surf.image_height || 1000;

    els.captionFolio.textContent = `${doc.witness.name} · ${surf.folio}`;
    els.captionMeta.textContent = `${doc.witness.date_range} · ${doc.witness.holding_institution}`;

    els.manuscriptFrame.style.width = `${state.imgWidth}px`;
    els.manuscriptFrame.style.height = `${state.imgHeight}px`;
    els.manuscriptImg.width = state.imgWidth;
    els.manuscriptImg.height = state.imgHeight;
    els.manuscriptImg.alt = `${doc.witness.name} (${surf.folio})`;

    const imgUrl = getSurfaceImageUrl(entry, surf);
    if (els.manuscriptImg.getAttribute('src') !== imgUrl) {
      els.manuscriptImg.src = imgUrl;
    }

    els.polygonLayer.setAttribute('viewBox', `0 0 ${state.imgWidth} ${state.imgHeight}`);

    if (els.folioSelect && els.folioSelect.value !== surf.surface_id) {
      els.folioSelect.value = surf.surface_id;
    }

    return changed;
  }

  function selectWitness(idx, opts = {}) {
    if (idx < 0 || idx >= state.witnesses.length) return;
    cancelTransientModes();
    state.witnessIdx = idx;
    state.queueFilter = 'all';
    state.railDirty = true;
    state.lastBatchUndo = null;
    els.witnessSelect.value = String(idx);
    syncQueueFilterButtons();

    const entry = currentWitness();
    const doc = entry.doc;

    const firstWord = doc.words.length ? doc.words[0] : null;
    state.selectedWordId = firstWord ? firstWord.id : null;
    state.hoveredWordId = null;

    const initialSurfId = firstWord ? getWordSurfaceId(doc, firstWord) : (doc.surface ? doc.surface.surface_id : null);
    state.activeSurfaceId = null;
    switchActiveSurface(initialSurfId);

    renderAll({ forceRail: true });
    if (els.readingScroll) els.readingScroll.scrollTop = 0;

    if (state.focusRafId) cancelAnimationFrame(state.focusRafId);
    state.focusRafId = requestAnimationFrame(() => {
      state.focusRafId = null;
      const sBbox = entry.surfaceFocusBboxes && state.activeSurfaceId ? entry.surfaceFocusBboxes[state.activeSurfaceId] : null;
      if (sBbox) {
        fitToBox(sBbox, false);
      } else if (entry.defaultFocusBbox) {
        fitToBox(entry.defaultFocusBbox, false);
      } else {
        fitToCanvas(false);
      }
    });

    if (!opts.initial) {
      showToast(`Loaded ${doc.witness.name}`);
    }
  }

  // --------------------------------------------------------------------------
  // Camera / Pan & Zoom
  // --------------------------------------------------------------------------

  function applyCamera(animate = false) {
    if (animate) {
      els.canvasTransform.style.transition = 'transform 220ms cubic-bezier(0.22, 1, 0.36, 1)';
    } else {
      els.canvasTransform.style.transition = 'none';
    }
    const { x, y, scale } = state.cam;
    els.canvasTransform.style.transform = `translate3d(${x}px, ${y}px, 0) scale(${scale})`;
    els.zoomReadout.textContent = `${Math.round(scale * 100)}%`;
  }

  function fitToBox(bbox, animate = true) {
    const rect = els.canvasStage.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const [bx, by, bw, bh] = bbox;
    const boxW = Math.max(40, bw * state.imgWidth);
    const boxH = Math.max(40, bh * state.imgHeight);
    const pad = 44;
    const availW = Math.max(120, rect.width - pad * 2);
    const availH = Math.max(120, rect.height - pad * 2);
    const scale = Math.max(0.35, Math.min(availW / boxW, availH / boxH, 3.2));
    const cx = (bx + bw / 2) * state.imgWidth;
    const cy = (by + bh / 2) * state.imgHeight;
    state.cam = {
      x: rect.width / 2 - cx * scale,
      y: rect.height / 2 - cy * scale,
      scale
    };
    applyCamera(animate);
  }

  function fitToCanvas(animate = true) {
    const rect = els.canvasStage.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const pad = 28;
    const availW = Math.max(120, rect.width - pad * 2);
    const availH = Math.max(120, rect.height - pad * 2);
    const scale = Math.min(availW / state.imgWidth, availH / state.imgHeight, 2.5);
    const x = (rect.width - state.imgWidth * scale) / 2;
    const y = (rect.height - state.imgHeight * scale) / 2;
    state.cam = { x, y, scale };
    applyCamera(animate);
  }

  function zoomAtPoint(factor, clientX, clientY, animate = false) {
    const rect = els.canvasStage.getBoundingClientRect();
    const px = clientX !== undefined ? clientX - rect.left : rect.width / 2;
    const py = clientY !== undefined ? clientY - rect.top : rect.height / 2;

    const oldScale = state.cam.scale;
    const newScale = Math.max(0.15, Math.min(8, oldScale * factor));
    const ratio = newScale / oldScale;

    state.cam.x = px - (px - state.cam.x) * ratio;
    state.cam.y = py - (py - state.cam.y) * ratio;
    state.cam.scale = newScale;
    applyCamera(animate);
  }

  function focusWordOnCanvas(word, opts = {}) {
    const doc = currentDoc();
    if (!doc || !word) return;
    const activeRegions = getRegionsForSurface(doc, word, state.activeSurfaceId);
    const regions = activeRegions.length ? activeRegions : (word.regions || []);
    if (!regions.length) return;

    const rect = els.canvasStage.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    let minX = 1, minY = 1, maxX = 0, maxY = 0;
    for (const r of regions) {
      const bbox = r.bbox || computeBBox(r.polygon);
      minX = Math.min(minX, bbox[0]);
      minY = Math.min(minY, bbox[1]);
      maxX = Math.max(maxX, bbox[0] + bbox[2]);
      maxY = Math.max(maxY, bbox[1] + bbox[3]);
    }
    const cx = ((minX + maxX) / 2) * state.imgWidth;
    const cy = ((minY + maxY) / 2) * state.imgHeight;
    const bw = Math.max(24, (maxX - minX) * state.imgWidth);
    const bh = Math.max(24, (maxY - minY) * state.imgHeight);

    const screenX = cx * state.cam.scale + state.cam.x;
    const screenY = cy * state.cam.scale + state.cam.y;
    const margin = 72;
    const isOutside =
      screenX < margin ||
      screenX > rect.width - margin ||
      screenY < margin ||
      screenY > rect.height - margin;

    if (opts.zoomIn) {
      const idealScale = Math.min(2.8, Math.min((rect.width * 0.28) / bw, (rect.height * 0.20) / bh));
      const targetScale = opts.resetScale
        ? Math.max(0.85, idealScale)
        : Math.max(state.cam.scale, Math.max(0.85, idealScale));
      state.cam.scale = Math.max(0.4, Math.min(3.4, targetScale));
      state.cam.x = rect.width / 2 - cx * state.cam.scale;
      state.cam.y = rect.height / 2 - cy * state.cam.scale;
      applyCamera(!opts.instant);
    } else if (isOutside || opts.centerAlways) {
      state.cam.x = rect.width / 2 - cx * state.cam.scale;
      state.cam.y = rect.height / 2 - cy * state.cam.scale;
      applyCamera(!opts.instant);
    }
  }

  function clientToNormalized(clientX, clientY) {
    const rect = els.canvasStage.getBoundingClientRect();
    const vx = clientX - rect.left;
    const vy = clientY - rect.top;
    const ix = (vx - state.cam.x) / state.cam.scale;
    const iy = (vy - state.cam.y) / state.cam.scale;
    return [clamp01(ix / state.imgWidth), clamp01(iy / state.imgHeight)];
  }

  // --------------------------------------------------------------------------
  // Rendering: Polygons, Reading Flow, Book Jumper, Inspector, Progress
  // --------------------------------------------------------------------------

  function renderAll(opts = {}) {
    renderProgress();
    renderBookNavBar();
    if (opts.forceRail || state.railDirty) {
      renderReadingRail();
      state.railDirty = false;
    } else {
      syncSelectedTokenInRail();
    }
    renderPolygons();
    renderInspector();
    updateEditChrome();
  }

  function renderProgress() {
    const entry = currentWitness();
    const doc = entry ? entry.doc : null;
    if (!doc || !doc.words.length) {
      els.progressLabel.textContent = '0 / 0 verified';
      els.progressFill.style.width = '0%';
      els.editsBadgeDot.classList.remove('is-visible');
      if (els.exceptionsCount) els.exceptionsCount.textContent = '(0)';
      return;
    }

    const total = doc.words.length;
    let humanCount = 0;
    let moeCount = 0;
    let flaggedCount = 0;
    let exceptionCount = 0;

    for (const w of doc.words) {
      const s = w.provenance ? w.provenance.status : 'auto_aligned';
      if (s === 'human_verified') humanCount += 1;
      else if (s === 'moe_consensus') moeCount += 1;
      else if (s === 'flagged_unmatchable') flaggedCount += 1;
      else exceptionCount += 1;
    }

    const clearCount = humanCount + moeCount + flaggedCount;
    const pct = Math.round((clearCount / total) * 100);
    const isMoeWitness = moeCount > 0 || doc.words.some(w => w.provenance && w.provenance.status === 'needs_review');

    els.progressLabel.textContent = isMoeWitness
      ? `${clearCount.toLocaleString()} / ${total.toLocaleString()} clear`
      : `${clearCount} / ${total} verified`;
    els.progressJumpBtn.title = isMoeWitness
      ? `${humanCount} human verified · ${moeCount} MoE consensus · ${exceptionCount} exceptions (click to jump)`
      : 'Jump to next unverified word (N)';
    els.progressFill.style.width = `${pct}%`;

    if (els.exceptionsCount) {
      els.exceptionsCount.textContent = `(${exceptionCount})`;
    }
    if (els.prevExceptionBtn) els.prevExceptionBtn.disabled = exceptionCount === 0;
    if (els.nextExceptionBtn) els.nextExceptionBtn.disabled = exceptionCount === 0;

    const edits = countSessionEdits(entry);
    els.editsBadgeDot.classList.toggle('is-visible', edits > 0);
    els.footerSessionHint.textContent = edits > 0
      ? `${edits} local edit${edits === 1 ? '' : 's'} saved`
      : (exceptionCount > 0 ? `${exceptionCount} exception${exceptionCount === 1 ? '' : 's'} in queue` : 'All tokens triaged');
  }

  function syncQueueFilterButtons() {
    if (els.filterAllBtn) {
      els.filterAllBtn.classList.toggle('is-active', state.queueFilter === 'all');
    }
    if (els.filterExceptionsBtn) {
      els.filterExceptionsBtn.classList.toggle('is-active', state.queueFilter === 'exceptions');
    }
  }

  function getWitnessChapters(doc) {
    if (!doc || !doc.words.length) return [];
    const seen = new Map();
    for (const w of doc.words) {
      const info = parseChapterInfo(w.verse_ref);
      if (info.chapter === null) continue;
      if (!seen.has(info.chapter)) {
        seen.set(info.chapter, {
          chapter: info.chapter,
          firstWordId: w.id,
          firstSurfaceId: getWordSurfaceId(doc, w)
        });
      }
    }
    return Array.from(seen.values());
  }

  function renderBookNavBar() {
    const doc = currentDoc();
    if (!doc || !els.bookNavBar) return;

    const chapters = getWitnessChapters(doc);
    const surfaces = getSurfaces(doc);
    const showNav = chapters.length > 1 || surfaces.length > 1;

    els.bookNavBar.classList.toggle('is-visible', showNav);
    if (!showNav) {
      els.chapterPills.innerHTML = '';
      els.folioSelect.innerHTML = '';
      els.folioSelectWrap.classList.remove('is-visible');
      return;
    }

    const activeWord = getActiveWord();
    const activeChapter = activeWord ? parseChapterInfo(activeWord.verse_ref).chapter : (chapters[0] ? chapters[0].chapter : null);

    if (chapters.length > 1) {
      els.chapterPills.innerHTML = chapters.map(ch => {
        const active = ch.chapter === activeChapter ? 'is-active' : '';
        return `<button type="button" class="chapter-pill ${active}" data-chapter="${ch.chapter}">Ch ${ch.chapter}</button>`;
      }).join('');
    } else {
      els.chapterPills.innerHTML = '';
    }

    const showFolios = surfaces.length > 1;
    els.folioSelectWrap.classList.toggle('is-visible', showFolios);
    if (showFolios) {
      const existingCount = els.folioSelect.options.length;
      const firstVal = existingCount ? els.folioSelect.options[0].value : '';
      if (existingCount !== surfaces.length || firstVal !== surfaces[0].surface_id) {
        els.folioSelect.innerHTML = surfaces.map(s => {
          const shortFolio = String(s.folio || s.surface_id)
            .replace(/\s*\(canvas\s+([^)]+)\)/i, ' · $1')
            .replace(/\s*\(Leningrad\s+B\s*19a\)/i, '');
          return `<option value="${escapeHtml(s.surface_id)}">${escapeHtml(shortFolio)}</option>`;
        }).join('');
      }
      if (state.activeSurfaceId) {
        els.folioSelect.value = state.activeSurfaceId;
      }
    }
  }

  function wordMatchesSearch(word, query) {
    if (!query) return true;
    const q = query.trim().toLowerCase();
    if (!q) return true;
    const fields = [
      word.diplomatic_text,
      word.normalized_text,
      word.gloss_en,
      word.lemma,
      word.verse_ref,
      word.strongs,
      word.id,
      ...(word.canonical_word_ids || [])
    ];
    return fields.some(f => f && String(f).toLowerCase().includes(q));
  }

  function syncSelectedTokenInRail() {
    if (!els.readingScroll) return;
    const prev = els.readingScroll.querySelector('.word-token.is-selected');
    if (prev && prev.getAttribute('data-word-id') !== state.selectedWordId) {
      prev.classList.remove('is-selected');
    }
    if (state.selectedWordId) {
      const next = els.readingScroll.querySelector(`[data-word-id="${CSS.escape(state.selectedWordId)}"]`);
      if (next) next.classList.add('is-selected');
    }
  }

  function renderReadingRail() {
    const doc = currentDoc();
    if (!doc || !doc.words.length) {
      els.readingScroll.innerHTML = '<div class="reading-empty">No aligned words in this witness.</div>';
      return;
    }

    const rtl = isRtlWitness(doc);
    const sClass = scriptClass(doc);
    const q = state.searchQuery.trim();
    const exceptionsOnly = state.queueFilter === 'exceptions';
    const isLargeBook = doc.words.length > 150;
    const chapters = getWitnessChapters(doc);
    const multiChapter = chapters.length > 1;

    // Filter base list when in Exceptions Only mode
    const sourceWords = exceptionsOnly ? doc.words.filter(isExceptionWord) : doc.words;

    if (exceptionsOnly && !sourceWords.length) {
      els.readingScroll.innerHTML = '<div class="reading-empty">All exceptions in this witness have been triaged.</div>';
      return;
    }

    // Group words by verse_ref preserving order
    const groups = [];
    const groupMap = new Map();
    for (const w of sourceWords) {
      if (!groupMap.has(w.verse_ref)) {
        const arr = [];
        groupMap.set(w.verse_ref, arr);
        groups.push({ verse: w.verse_ref, words: arr });
      }
      groupMap.get(w.verse_ref).push(w);
    }

    const parts = [];
    let matchTotal = 0;
    let lastChapter = null;

    for (const g of groups) {
      const groupHasMatch = !q || g.words.some(w => wordMatchesSearch(w, q));
      if (q && isLargeBook && !groupHasMatch) continue;

      if (multiChapter) {
        const ch = parseChapterInfo(g.verse).chapter;
        if (ch !== null && ch !== lastChapter) {
          lastChapter = ch;
          const surf = getSurfaceById(doc, getWordSurfaceId(doc, g.words[0]));
          const folioNote = surf ? surf.folio : '';
          parts.push(
            `<div class="chapter-divider" id="chapter-section-${ch}">` +
              `<span>Chapter ${ch}</span>` +
              (folioNote ? `<span class="chapter-divider-meta">${escapeHtml(folioNote)}</span>` : '') +
            `</div>`
          );
        }
      }

      const tokensHtml = g.words.map(w => {
        const matches = wordMatchesSearch(w, q);
        if (matches) matchTotal += 1;
        const isSelected = w.id === state.selectedWordId;
        const isHovered = w.id === state.hoveredWordId;
        const classes = ['word-token'];
        if (isSelected) classes.push('is-selected');
        if (isHovered) classes.push('is-hovered');
        if (q && !matches) classes.push('is-dimmed');

        const displayScript = w.diplomatic_text || w.normalized_text || '—';
        const gloss = w.gloss_en || (w.relation === 'lacuna' ? '[lacuna]' : '');
        const status = w.provenance ? w.provenance.status : 'auto_aligned';
        return (
          `<button type="button" class="${classes.join(' ')}" data-word-id="${escapeHtml(w.id)}" title="${escapeHtml(w.verse_ref)} · ${escapeHtml(STATUS_LABELS[status] || status)}">` +
            `<span class="word-token-dot" data-status="${escapeHtml(status)}"></span>` +
            `<span class="word-token-script ${sClass}">${escapeHtml(displayScript)}</span>` +
            (gloss ? `<span class="word-token-gloss">${escapeHtml(gloss)}</span>` : '') +
          `</button>`
        );
      }).join('');

      parts.push(
        `<div class="verse-block">` +
          `<div class="verse-label"><span>${escapeHtml(g.verse)}</span></div>` +
          `<div class="verse-tokens" dir="${rtl ? 'rtl' : 'ltr'}">${tokensHtml}</div>` +
        `</div>`
      );
    }

    if (q && matchTotal === 0) {
      parts.push(`<div class="reading-empty">No tokens match “${escapeHtml(q)}”.</div>`);
    }

    els.readingScroll.innerHTML = parts.join('');
  }

  function renderPolygons() {
    const doc = currentDoc();
    if (!doc) {
      els.polygonLayer.innerHTML = '';
      return;
    }

    const activeWord = getActiveWord();
    const activeVerse = activeWord ? activeWord.verse_ref : null;
    const isEditing = state.mode === 'edit' && state.editDraft;
    const W = state.imgWidth;
    const H = state.imgHeight;
    const svgNS = 'http://www.w3.org/2000/svg';
    const activeSurfId = state.activeSurfaceId || (doc.surface ? doc.surface.surface_id : null);
    const primarySurfId = doc.surface ? doc.surface.surface_id : null;

    const frag = document.createDocumentFragment();

    // Filter to words with at least one region on the active surface, and draw selected word last
    const surfaceWords = [];
    for (const rawWord of doc.words) {
      const word = (isEditing && rawWord.id === state.editDraft.id) ? state.editDraft : rawWord;
      const regs = (word.regions || []).filter(r => (r.surface_id || primarySurfId) === activeSurfId);
      if (regs.length) {
        surfaceWords.push({ word, regions: regs });
      }
    }

    surfaceWords.sort((a, b) => {
      if (a.word.id === state.selectedWordId) return 1;
      if (b.word.id === state.selectedWordId) return -1;
      return 0;
    });

    for (const { word, regions } of surfaceWords) {
      const isSelected = word.id === state.selectedWordId;
      const isHovered = word.id === state.hoveredWordId;
      const status = word.provenance ? word.provenance.status : 'auto_aligned';

      let visibilityClass = '';
      if (state.overlayMode === 'off' && !(isEditing && isSelected)) {
        visibilityClass = 'is-hidden';
      } else if (state.overlayMode === 'word' && !isSelected && !isHovered) {
        visibilityClass = 'is-hidden';
      } else if (state.overlayMode === 'verse' && activeVerse && word.verse_ref !== activeVerse && !isSelected) {
        visibilityClass = 'is-dimmed';
      } else if (state.queueFilter === 'exceptions' && !isExceptionWord(word) && !isSelected && !isHovered) {
        visibilityClass = 'is-dimmed';
      }

      if (regions.length > 1 && (isSelected || isHovered)) {
        for (let i = 0; i < regions.length - 1; i++) {
          const b1 = regions[i].bbox || computeBBox(regions[i].polygon);
          const b2 = regions[i + 1].bbox || computeBBox(regions[i + 1].polygon);
          const x1 = (b1[0] + b1[2] / 2) * W;
          const y1 = (b1[1] + b1[3] / 2) * H;
          const x2 = (b2[0] + b2[2] / 2) * W;
          const y2 = (b2[1] + b2[3] / 2) * H;
          const cx = (x1 + x2) / 2;
          const cy = Math.min(y1, y2) - 18;
          const path = document.createElementNS(svgNS, 'path');
          path.setAttribute('d', `M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`);
          path.setAttribute('class', 'split-connector');
          frag.appendChild(path);
        }
      }

      regions.forEach((region, rIdx) => {
        if (!region.polygon || region.polygon.length < 3) return;
        const origIdx = word.regions.indexOf(region);
        const pts = region.polygon
          .map(p => `${(p[0] * W).toFixed(2)},${(p[1] * H).toFixed(2)}`)
          .join(' ');
        const poly = document.createElementNS(svgNS, 'polygon');
        poly.setAttribute('points', pts);
        poly.setAttribute('data-word-id', word.id);
        poly.setAttribute('data-region-idx', String(origIdx >= 0 ? origIdx : rIdx));
        poly.setAttribute('data-status', status);

        const cls = ['word-poly'];
        if (visibilityClass) cls.push(visibilityClass);
        if (isHovered) cls.push('is-hovered');
        if (isSelected) cls.push('is-selected');
        if (isEditing && isSelected) cls.push('is-editing');
        poly.setAttribute('class', cls.join(' '));
        frag.appendChild(poly);
      });
    }

    // Vertex handles when editing active word
    if (isEditing && state.editDraft.regions && state.editDraft.regions.length) {
      const handleRadius = Math.max(4.5, 6 / Math.max(0.5, state.cam.scale));
      const midRadius = Math.max(3.2, 4.2 / Math.max(0.5, state.cam.scale));

      state.editDraft.regions.forEach((region, rIdx) => {
        if ((region.surface_id || primarySurfId) !== activeSurfId) return;
        const poly = region.polygon || [];
        if (poly.length < 3) return;

        for (let i = 0; i < poly.length; i++) {
          const p1 = poly[i];
          const p2 = poly[(i + 1) % poly.length];
          const mx = ((p1[0] + p2[0]) / 2) * W;
          const my = ((p1[1] + p2[1]) / 2) * H;
          const mid = document.createElementNS(svgNS, 'circle');
          mid.setAttribute('cx', mx.toFixed(2));
          mid.setAttribute('cy', my.toFixed(2));
          mid.setAttribute('r', midRadius.toFixed(2));
          mid.setAttribute('class', 'edit-midpoint');
          mid.setAttribute('data-region-idx', String(rIdx));
          mid.setAttribute('data-insert-idx', String(i + 1));
          mid.setAttribute('title', 'Click to add vertex');
          frag.appendChild(mid);
        }

        poly.forEach((pt, vIdx) => {
          const c = document.createElementNS(svgNS, 'circle');
          c.setAttribute('cx', (pt[0] * W).toFixed(2));
          c.setAttribute('cy', (pt[1] * H).toFixed(2));
          c.setAttribute('r', handleRadius.toFixed(2));
          c.setAttribute('class', 'edit-vertex');
          c.setAttribute('data-region-idx', String(rIdx));
          c.setAttribute('data-vertex-idx', String(vIdx));
          frag.appendChild(c);
        });
      });
    }

    els.polygonLayer.innerHTML = '';
    els.polygonLayer.appendChild(frag);
  }

  function updateEditChrome() {
    const isEditing = state.mode === 'edit';
    els.canvasEditBar.classList.toggle('is-visible', isEditing);
    els.canvasStage.classList.toggle('is-editing', isEditing);
  }

  function getCleanLinePeers(doc, word) {
    if (!doc || !word || !word.provenance || word.provenance.status !== 'moe_consensus') return [];
    const r0 = word.regions && word.regions[0];
    if (!r0) return [];
    const primarySid = doc.surface ? doc.surface.surface_id : null;
    const surfId = r0.surface_id || primarySid;
    const colIdx = r0.column_index ?? 0;
    const lineIdx = r0.line_index ?? 0;

    return doc.words.filter(w => {
      if (!w.provenance || w.provenance.status !== 'moe_consensus') return false;
      return (w.regions || []).some(r =>
        (r.surface_id || primarySid) === surfId &&
        (r.column_index ?? 0) === colIdx &&
        (r.line_index ?? 0) === lineIdx
      );
    });
  }

  const PALEOGRAPHY_RESOLUTION_LABELS = {
    direct_tier1_exact: 'Direct Tier-1 Exact Match',
    nomen_sacrum_convention: 'Nomen Sacrum Convention',
    codex_itacism_ei_i: 'Codex Itacism (ΕΙ ↔ Ι)',
    codex_orthography: 'Alexandrian Codex Orthography',
    codex_itacism_and_nu: 'Itacism + Movable-ν',
    codex_orthography_and_nu: 'Codex Orthography + Movable-ν',
    line_end_nu_bar: 'Line-End Suspended-ν Overbar',
    movable_nu_convention: 'Movable-ν Convention',
    corrector2_reinker: '10th-c. Corrector2 Re-Inker',
    illuminated_gutter_initial: 'Illuminated Gutter Drop-Cap',
    tc_known_codex_variant: 'TC Confirmed Codex Variant (B*)',
    tc_scribal_omission: 'TC Confirmed B* Scribal Omission',
    tc_corrector1_marginalia: 'TC Confirmed Corrector1 Marginalia',
    tc_word_order_transposition: 'TC Confirmed B* Transposition',
    tc_scribal_error_corrected: 'TC Confirmed B* Slip (Corrected)',
    majuscule_confusable_ctc_verified: 'Uncial Confusable (Kraken CTC Verified)',
    hebrew_confusable_ctc_verified: 'Masoretic Confusable (Kraken CTC Verified)',
    custodes_line_sync_verified: 'Masoretic Custodes Margin Sync',
    physical_stain_confirmed: 'Physical Parchment Stain (INTF <unclear>)',
    judge_verified_clean: 'Expert 4 Guided Judge Clean',
    human_verified: 'Human Verified',
  };

  const APPARATUS_CATEGORY_LABELS = {
    scribal_omission: 'B* Scribal Omission',
    corrector1_marginalia: 'Corrector1 Marginal Insertion',
    scribal_error_corrected: 'B* Scribal Error (Repaired)',
    known_codex_variant: 'Known Codex Variant (B*)',
    word_order_transposition: 'B* Word-Order Transposition',
    corrector2_reinker: 'Corrector2 Re-Inker Edit',
    codex_orthography: 'Codex Orthography / Itacism',
    physical_stain_unclear: 'Physical Stain / Unclear Ink',
  };

  function renderTextualCriticismHtml(word, doc) {
    const tc = word && word.textual_criticism;
    if (!tc || typeof tc !== 'object') return '';
    const sClass = scriptClass(doc);
    const catLabel = APPARATUS_CATEGORY_LABELS[tc.apparatus_category] || tc.apparatus_category || 'Textual Apparatus';
    const parts = [];
    if (tc.critical_base) {
      parts.push(`<span><strong>Critical Base:</strong> <span class="${sClass}">${escapeHtml(tc.critical_base)}</span></span>`);
    }
    if (tc.witness_firsthand !== undefined && tc.witness_firsthand !== null) {
      const wf = tc.witness_firsthand
        ? `<span class="${sClass}">${escapeHtml(tc.witness_firsthand)}</span>`
        : '<em>∅ (omitted by firsthand)</em>';
      parts.push(`<span><strong>Witness Firsthand:</strong> ${wf}</span>`);
    }
    if (Array.isArray(tc.corrector_readings) && tc.corrector_readings.length) {
      const crStr = tc.corrector_readings
        .map(c => `${escapeHtml(c.hand)}: <span class="${sClass}">${escapeHtml(c.text)}</span>`)
        .join(' · ');
      parts.push(`<span><strong>Corrector:</strong> ${crStr}</span>`);
    }
    const noteLine = tc.scholarly_note ? `<div style="margin-top:4px;">${escapeHtml(tc.scholarly_note)}</div>` : '';
    const srcLine = tc.source ? `<div style="margin-top:4px;font-size:11px;opacity:0.78;">Source: ${escapeHtml(tc.source)}</div>` : '';
    return (
      `<div class="variant-callout tc-apparatus-callout" data-tc-category="${escapeHtml(tc.apparatus_category || '')}">` +
        `<span class="variant-callout-label">Textual Criticism Apparatus · ${escapeHtml(catLabel)}</span>` +
        `<div style="display:flex;flex-direction:column;gap:2px;">${parts.join('')}</div>` +
        noteLine +
        srcLine +
      `</div>`
    );
  }

  function renderMoEAuditHtml(word, doc) {
    const experts = word && word.provenance && word.provenance.experts;
    if (!experts || typeof experts !== 'object') return '';

    const sClass = scriptClass(doc);
    const tier = experts.consensus_tier || '';
    const tierLabel = TIER_LABELS[tier] || (tier ? tier : '');

    const rows = [];
    if (experts.layout_snr !== undefined && experts.layout_snr !== null) {
      const snrNum = Number(experts.layout_snr);
      const snrText = snrNum <= 1 ? `${Math.round(snrNum * 100)}% ink SNR` : `${snrNum.toFixed(1)} ink SNR`;
      rows.push(['Expert 1 · Ink SNR', escapeHtml(snrText)]);
    }
    if (experts.aligner_score !== undefined || experts.aligner_method) {
      const score = experts.aligner_score ?? word.provenance.confidence ?? 0;
      const pct = Math.round(Number(score) * 100);
      const methodStr = experts.aligner_method || word.provenance.method || 'forced_align';
      const isKraken = String(methodStr).toLowerCase().includes('kraken');
      const label = isKraken ? 'Expert 2 · Kraken CTC' : 'Expert 2 · Aligner';
      const ctcExtras = [];
      if (experts.ctc_log_prob !== undefined && experts.ctc_log_prob !== null) {
        ctcExtras.push(`logP ${Number(experts.ctc_log_prob).toFixed(2)}`);
      }
      if (experts.ctc_margin !== undefined && experts.ctc_margin !== null) {
        ctcExtras.push(`margin ${Number(experts.ctc_margin).toFixed(2)}`);
      }
      const extraStr = ctcExtras.length ? ` · ${escapeHtml(ctcExtras.join(', '))}` : '';
      rows.push([
        label,
        `<span class="mono-code">${escapeHtml(methodStr)}</span> · <strong>${pct}%</strong> CTC alignment${extraStr}`
      ]);
    }
    if (experts.vlm_blind_text !== undefined) {
      const vlmText = experts.vlm_blind_text
        ? `<span class="${sClass}">${escapeHtml(experts.vlm_blind_text)}</span>`
        : '<span class="ink-muted">—</span>';
      const distPart = (experts.vlm_edit_distance !== undefined && experts.vlm_edit_distance !== null)
        ? ` · dist ${experts.vlm_edit_distance}`
        : '';
      const dmgPart = experts.vlm_damage_flag ? ' · <strong>stain/damage</strong>' : '';
      rows.push(['Expert 3 · Blind Gemini', `${vlmText}${distPart}${dmgPart}`]);
    }
    if (experts.judge_verdict || experts.judge_rationale) {
      const vLabel = JUDGE_VERDICT_LABELS[experts.judge_verdict] || experts.judge_verdict || 'Reviewed';
      rows.push(['Expert 4 · Judge', `<strong>${escapeHtml(vLabel)}</strong>`]);
    }
    if (experts.paleography_resolution) {
      const pLabel = PALEOGRAPHY_RESOLUTION_LABELS[experts.paleography_resolution] || experts.paleography_resolution;
      rows.push(['Paleography / TC', `<strong>${escapeHtml(pLabel)}</strong>`]);
    }
    if (tierLabel) {
      rows.push(['Consensus Gate', escapeHtml(tierLabel)]);
    }

    if (!rows.length) return '';

    const rowsHtml = rows.map(([k, v]) =>
      `<dt class="meta-term">${escapeHtml(k)}</dt><dd class="meta-val">${v}</dd>`
    ).join('');

    const rationaleHtml = experts.judge_rationale
      ? `<div class="moe-rationale">${escapeHtml(experts.judge_rationale)}</div>`
      : '';

    return (
      `<details class="tech-disclosure moe-disclosure">` +
        `<summary>` +
          `<span>MoE Expert Audit</span>` +
          `<span class="moe-summary-right">` +
            (tierLabel ? `<span class="moe-tier-pill" data-tier="${escapeHtml(tier)}">${escapeHtml(tierLabel)}</span>` : '') +
            `<svg class="tech-disclosure-chevron" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4.5 6.5L8 10l3.5-3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>` +
          `</span>` +
        `</summary>` +
        `<div class="tech-disclosure-body">` +
          `<dl class="moe-expert-list">${rowsHtml}</dl>` +
          rationaleHtml +
        `</div>` +
      `</details>`
    );
  }

  function renderInspector() {
    const doc = currentDoc();
    const word = getActiveWord();

    if (!doc || !word) {
      els.inspectorScroll.innerHTML = '<div class="inspector-empty">Select any manuscript ink polygon or reading token to inspect alignment details.</div>';
      return;
    }

    const sClass = scriptClass(doc);
    const activeIdx = doc.words.findIndex(w => w.id === word.id);
    const hasPrev = activeIdx > 0;
    const hasNext = activeIdx >= 0 && activeIdx < doc.words.length - 1;
    const status = word.provenance ? word.provenance.status : 'auto_aligned';
    const statusText = STATUS_LABELS[status] || status;
    const wordSurface = getSurfaceById(doc, getWordSurfaceId(doc, word));

    let actionPanelHtml = '';

    if (state.mode === 'edit' && state.editDraft) {
      const draft = state.editDraft;
      const regionsHtml = (draft.regions || []).map((r, idx) => {
        const bboxStr = (r.bbox || computeBBox(r.polygon)).map(n => n.toFixed(3)).join(', ');
        return (
          `<div class="region-row ${idx === state.activeRegionIdx ? 'is-active-region' : ''}">` +
            `<span class="region-row-meta">` +
              `<span>Region ${idx + 1} · L${(r.line_index ?? 0) + 1}</span>` +
              `<span class="region-row-coords">[${bboxStr}]</span>` +
            `</span>` +
            (draft.regions.length > 1
              ? `<button type="button" class="region-remove-btn" data-remove-region="${idx}" title="Remove split region">Remove</button>`
              : '') +
          `</div>`
        );
      }).join('');

      const handOptions = SCRIBE_HANDS.map(h =>
        `<option value="${h.value}" ${draft.scribe_hand === h.value ? 'selected' : ''}>${escapeHtml(h.label)}</option>`
      ).join('');

      const relOptions = RELATIONS.map(r =>
        `<option value="${r.value}" ${draft.relation === r.value ? 'selected' : ''}>${escapeHtml(r.label)}</option>`
      ).join('');

      actionPanelHtml = (
        `<div class="verify-panel">` +
          `<p class="edit-panel-guide">Drag polygon vertices on the manuscript to hug the exact ink, or add a split region if this word wraps across lines.</p>` +
          `<div class="region-list">${regionsHtml || '<div class="region-row">No polygon yet — click + Split Region on canvas</div>'}</div>` +
          `<div class="edit-fields-grid">` +
            `<label class="field-label">Scribe Hand<select class="field-select" id="editHandSelect">${handOptions}</select></label>` +
            `<label class="field-label">Relation<select class="field-select" id="editRelationSelect">${relOptions}</select></label>` +
            `<label class="field-label field-input-full">Reviewer Note (optional)<input type="text" class="field-input" id="editNoteInput" value="${escapeHtml(draft.notes || '')}" placeholder="e.g., Overline abbr., faint tail on final letter"></label>` +
          `</div>` +
          `<div class="verify-actions">` +
            `<button type="button" class="btn btn-verified" id="confirmVerifyBtn">Confirm Verified</button>` +
            `<button type="button" class="btn btn-secondary" id="cancelEditBtn">Cancel</button>` +
          `</div>` +
        `</div>`
      );
    } else if (state.mode === 'flag') {
      const optionsHtml = FLAG_REASONS.map(r => {
        const checked = state.flagReason === r.value;
        return (
          `<label class="flag-option ${checked ? 'is-selected' : ''}">` +
            `<input type="radio" name="flagReason" value="${r.value}" ${checked ? 'checked' : ''}>` +
            `<span>${escapeHtml(r.label)}</span>` +
          `</label>`
        );
      }).join('');

      actionPanelHtml = (
        `<div class="verify-panel">` +
          `<p class="flag-panel-title">Flag unmatchable ink (keeps dataset honest)</p>` +
          `<div class="flag-reasons" id="flagReasonsGroup">${optionsHtml}</div>` +
          `<label class="field-label" style="margin-bottom: 10px;">Details (optional)<input type="text" class="field-input" id="flagNoteInput" value="${escapeHtml(state.flagNote)}" placeholder="Describe parchment tear, erasure, or omission"></label>` +
          `<div class="verify-actions">` +
            `<button type="button" class="btn btn-escape" id="submitFlagBtn" style="flex: 1;">Submit Flag</button>` +
            `<button type="button" class="btn btn-secondary" id="cancelFlagBtn">Cancel</button>` +
          `</div>` +
        `</div>`
      );
    } else {
      const primaryLabel = status === 'human_verified' ? 'Re-adjust Polygon' : 'Verify / Adjust';
      let flaggedBanner = '';
      if (status === 'flagged_unmatchable') {
        const reasonObj = FLAG_REASONS.find(r => r.value === word.provenance.flag_reason);
        const reasonLabel = reasonObj ? reasonObj.label : (word.provenance.flag_reason || 'Unmatchable');
        flaggedBanner = (
          `<div class="flag-banner">` +
            `<span><strong>Flagged:</strong> ${escapeHtml(reasonLabel)}</span>` +
          `</div>`
        );
      }

      const linePeers = getCleanLinePeers(doc, word);
      const approveLineHtml = linePeers.length > 0
        ? `<button type="button" class="btn btn-batch-line" id="approveLineBtn">Approve Clean Line (${linePeers.length} word${linePeers.length === 1 ? '' : 's'})</button>`
        : '';

      const USFM_SLUG_MAP = {
        GEN: 'genesis', EXO: 'exodus', LEV: 'leviticus', NUM: 'numbers', DEU: 'deuteronomy',
        JOS: 'joshua', JDG: 'judges', RUT: 'ruth', '1SA': '1-samuel', '2SA': '2-samuel',
        '1KI': '1-kings', '2KI': '2-kings', '1CH': '1-chronicles', '2CH': '2-chronicles',
        EZR: 'ezra', NEH: 'nehemiah', EST: 'esther', JOB: 'job', PSA: 'psalms', PRO: 'proverbs',
        ECC: 'ecclesiastes', SNG: 'song-of-solomon', ISA: 'isaiah', JER: 'jeremiah',
        LAM: 'lamentations', EZK: 'ezekiel', DAN: 'daniel', HOS: 'hosea', JOL: 'joel',
        AMO: 'amos', OBA: 'obadiah', JON: 'jonah', MIC: 'micah', NAM: 'nahum', HAB: 'habakkuk',
        ZEP: 'zephaniah', HAG: 'haggai', ZEC: 'zechariah', MAL: 'malachi',
        MAT: 'matthew', MRK: 'mark', LUK: 'luke', JHN: 'john', ACT: 'acts', ROM: 'romans',
        '1CO': '1-corinthians', '2CO': '2-corinthians', GAL: 'galatians', EPH: 'ephesians',
        PHP: 'philippians', COL: 'colossians', '1TH': '1-thessalonians', '2TH': '2-thessalonians',
        '1TI': '1-timothy', '2TI': '2-timothy', TIT: 'titus', PHM: 'philemon', HEB: 'hebrews',
        JAS: 'james', '1PE': '1-peter', '2PE': '2-peter', '1JN': '1-john', '2JN': '2-john',
        '3JN': '3-john', JUD: 'jude', REV: 'revelation',
      };
      let sourcesLinkHtml = '';
      const vMatch = String(word.verse_ref || '').match(/^([1-3]?[A-Z]{2,3})\s+(\d+):(\d+)/i);
      if (vMatch) {
        const slug = USFM_SLUG_MAP[vMatch[1].toUpperCase()];
        if (slug) {
          const sourcesUrl = `https://sources-bible.pages.dev/?book=${encodeURIComponent(slug)}&ch=${vMatch[2]}&v=${vMatch[3]}&tab=scroll`;
          sourcesLinkHtml = (
            `<a class="btn btn-secondary" href="${sourcesUrl}" target="_blank" rel="noopener noreferrer" ` +
            `style="display:block;text-align:center;text-decoration:none;margin-top:8px;">` +
            `Edit in Context on SOURCES Bible ↗</a>`
          );
        }
      }

      actionPanelHtml = (
        `<div class="verify-panel">` +
          flaggedBanner +
          `<div class="verify-actions">` +
            `<button type="button" class="btn btn-primary" id="startEditBtn">${primaryLabel}</button>` +
            `<button type="button" class="btn btn-escape" id="startFlagBtn">Can't match / Flag</button>` +
          `</div>` +
          approveLineHtml +
          sourcesLinkHtml +
        `</div>`
      );
    }

    // Build clean metadata rows — omit missing fields (P4 zero boilerplate)
    const metaRows = [];
    if (word.canonical_word_ids && word.canonical_word_ids.length) {
      metaRows.push(['MACULA ID', word.canonical_word_ids.map(id => `<span class="mono-code">${escapeHtml(id)}</span>`).join(' ')]);
    }
    if (word.normalized_text && word.normalized_text !== word.diplomatic_text) {
      metaRows.push(['Normalized', `<span class="${sClass}">${escapeHtml(word.normalized_text)}</span>`]);
    }
    if (word.lemma) {
      metaRows.push(['Lemma', `<span class="${sClass}">${escapeHtml(word.lemma)}</span>`]);
    }
    if (word.strongs || word.morphology) {
      const parts = [];
      if (word.strongs) parts.push(`<span class="mono-code">${escapeHtml(word.strongs)}</span>`);
      if (word.morphology) parts.push(`<span class="mono-code">${escapeHtml(word.morphology)}</span>`);
      metaRows.push(['Grammar', parts.join(' ')]);
    }
    const handObj = SCRIBE_HANDS.find(h => h.value === word.scribe_hand);
    const relObj = RELATIONS.find(r => r.value === word.relation);
    metaRows.push(['Scribe & Link', `${escapeHtml(handObj ? handObj.label : word.scribe_hand)} · ${escapeHtml(relObj ? relObj.label : word.relation)}`]);

    if (word.regions && word.regions.length > 1) {
      metaRows.push(['Layout', `Split across ${word.regions.length} line regions`]);
    }

    const metaHtml = metaRows.map(([term, val]) =>
      `<dt class="meta-term">${escapeHtml(term)}</dt><dd class="meta-val">${val}</dd>`
    ).join('');

    const tcHtml = renderTextualCriticismHtml(word, doc);
    const notesHtml = word.notes && !(word.textual_criticism && word.textual_criticism.scholarly_note === word.notes)
      ? `<div class="variant-callout"><span class="variant-callout-label">Textual &amp; Paleographic Note</span>${escapeHtml(word.notes)}</div>`
      : '';

    const moeAuditHtml = renderMoEAuditHtml(word, doc);

    const confPct = Math.round(((word.provenance && word.provenance.confidence) || 0) * 100);
    const techRegions = JSON.stringify((word.regions || []).map(r => ({
      surface: r.surface_id || (doc.surface ? doc.surface.surface_id : undefined),
      line: r.line_index,
      col: r.column_index,
      bbox: r.bbox,
      pts: (r.polygon || []).length
    })));

    els.inspectorScroll.innerHTML = (
      `<div class="inspector-header">` +
        `<div class="inspector-word-group">` +
          `<div class="inspector-verse-row">` +
            `<span class="inspector-verse-ref">${escapeHtml(word.verse_ref)}</span>` +
            `<span class="status-chip" data-status="${escapeHtml(status)}">${escapeHtml(statusText)}</span>` +
          `</div>` +
          `<div class="inspector-script-row">` +
            `<span class="inspector-diplomatic ${sClass}">${escapeHtml(word.diplomatic_text || (word.relation === 'omission' ? '[omitted in B*]' : (word.normalized_text || '—')))}</span>` +
            (word.gloss_en ? `<span class="inspector-gloss">“${escapeHtml(word.gloss_en)}”</span>` : '') +
          `</div>` +
        `</div>` +
        `<div class="word-steppers">` +
          `<button type="button" class="stepper-btn" id="prevWordBtn" ${hasPrev ? '' : 'disabled'} aria-label="Previous word" title="Previous word (←)">‹</button>` +
          `<button type="button" class="stepper-btn" id="nextWordBtn" ${hasNext ? '' : 'disabled'} aria-label="Next word" title="Next word (→)">›</button>` +
        `</div>` +
      `</div>` +

      actionPanelHtml +

      `<dl class="meta-list">${metaHtml}</dl>` +
      tcHtml +
      notesHtml +
      moeAuditHtml +

      `<details class="tech-disclosure">` +
        `<summary>` +
          `<span>Provenance &amp; standoff coordinates</span>` +
          `<svg class="tech-disclosure-chevron" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M4.5 6.5L8 10l3.5-3.5" stroke-linecap="round" stroke-linejoin="round"/></svg>` +
        `</summary>` +
        `<div class="tech-disclosure-body">` +
          `<dl class="meta-list" style="margin-bottom: 6px;">` +
            `<dt class="meta-term">Token ID</dt><dd class="meta-val"><span class="mono-code">${escapeHtml(word.id)}</span></dd>` +
            `<dt class="meta-term">Method</dt><dd class="meta-val">${escapeHtml(word.provenance.method)} (${confPct}%)</dd>` +
            (wordSurface ? `<dt class="meta-term">Surface</dt><dd class="meta-val">${escapeHtml(wordSurface.folio)} <span class="mono-code">${escapeHtml(wordSurface.surface_id)}</span></dd>` : '') +
            (wordSurface && wordSurface.iiif_canvas ? `<dt class="meta-term">IIIF Canvas</dt><dd class="meta-val"><span class="mono-code">${escapeHtml(wordSurface.iiif_canvas)}</span></dd>` : '') +
          `</dl>` +
          `<pre class="coords-pre">${escapeHtml(techRegions)}</pre>` +
        `</div>` +
      `</details>`
    );

    wireInspectorEvents();
  }

  // --------------------------------------------------------------------------
  // Selection, Multi-Folio Navigation, Batch Approval & Flagging Actions
  // --------------------------------------------------------------------------

  function selectWord(wordId, opts = {}) {
    const doc = currentDoc();
    if (!doc) return;
    const word = doc.words.find(w => w.id === wordId);
    if (!word) return;

    if (state.mode !== 'inspect') {
      cancelTransientModes({ silent: true });
    }

    const targetSurfaceId = getWordSurfaceId(doc, word);
    const surfaceChanged = targetSurfaceId ? switchActiveSurface(targetSurfaceId) : false;

    state.selectedWordId = word.id;
    renderAll({ forceRail: !!opts.forceRail });

    if (opts.scrollToChapter) {
      const secEl = document.getElementById(`chapter-section-${opts.scrollToChapter}`);
      if (secEl) {
        els.readingScroll.scrollTop = Math.max(0, secEl.offsetTop - 8);
      } else {
        const tokenEl = els.readingScroll.querySelector(`[data-word-id="${CSS.escape(word.id)}"]`);
        if (tokenEl) tokenEl.scrollIntoView({ block: 'start', inline: 'nearest', behavior: 'auto' });
      }
    } else {
      const tokenEl = els.readingScroll.querySelector(`[data-word-id="${CSS.escape(word.id)}"]`);
      if (tokenEl) {
        tokenEl.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: opts.instantScroll ? 'auto' : 'smooth' });
      }
    }

    if (state.focusRafId) {
      cancelAnimationFrame(state.focusRafId);
      state.focusRafId = null;
    }

    if (opts.panCanvas !== false) {
      const doFocus = () => {
        state.focusRafId = null;
        if (surfaceChanged) {
          focusWordOnCanvas(word, { zoomIn: true, centerAlways: true, resetScale: true, instant: true });
        } else {
          focusWordOnCanvas(word, { zoomIn: !!opts.zoomIn, centerAlways: !!opts.centerAlways });
        }
      };
      if (surfaceChanged) {
        state.focusRafId = requestAnimationFrame(doFocus);
      } else {
        doFocus();
      }
    }

    if (opts.switchMobileInspector && window.innerWidth <= 900) {
      setMobileTab('inspector');
    }
  }

  function stepWord(delta) {
    const doc = currentDoc();
    if (!doc || !doc.words.length) return;
    const idx = doc.words.findIndex(w => w.id === state.selectedWordId);
    const nextIdx = Math.max(0, Math.min(doc.words.length - 1, (idx === -1 ? 0 : idx + delta)));
    selectWord(doc.words[nextIdx].id);
  }

  function stepException(delta) {
    const doc = currentDoc();
    if (!doc || !doc.words.length) return;
    const total = doc.words.length;
    const curIdx = Math.max(0, doc.words.findIndex(w => w.id === state.selectedWordId));
    const step = delta >= 0 ? 1 : -1;

    for (let offset = 1; offset <= total; offset++) {
      const idx = (curIdx + step * offset + total * 2) % total;
      const candidate = doc.words[idx];
      if (isExceptionWord(candidate)) {
        selectWord(candidate.id, { zoomIn: true, centerAlways: true, instantScroll: true, switchMobileInspector: true });
        return;
      }
    }
    showToast('All exceptions in this witness are triaged.');
  }

  function jumpToNextUnverified() {
    const doc = currentDoc();
    if (!doc || !doc.words.length) return;
    const curIdx = doc.words.findIndex(w => w.id === state.selectedWordId);
    const total = doc.words.length;

    // Prefer exceptions first
    for (let offset = 1; offset <= total; offset++) {
      const candidate = doc.words[(curIdx + offset) % total];
      if (isExceptionWord(candidate)) {
        selectWord(candidate.id, { zoomIn: true, centerAlways: true, instantScroll: true, switchMobileInspector: true });
        return;
      }
    }
    // Otherwise any non-human-verified word
    for (let offset = 1; offset <= total; offset++) {
      const candidate = doc.words[(curIdx + offset) % total];
      if (candidate.provenance.status !== 'human_verified' && candidate.provenance.status !== 'flagged_unmatchable') {
        selectWord(candidate.id, { zoomIn: false, instantScroll: true, switchMobileInspector: true });
        return;
      }
    }
    showToast('All words in this witness are verified or flagged.');
  }

  function jumpToChapter(chapterNum) {
    const doc = currentDoc();
    if (!doc || !doc.words.length) return;
    const chapterWords = doc.words.filter(w => parseChapterInfo(w.verse_ref).chapter === chapterNum);
    if (!chapterWords.length) return;

    let target = chapterWords[0];
    if (state.queueFilter === 'exceptions') {
      const exc = chapterWords.find(isExceptionWord);
      if (exc) {
        target = exc;
      } else {
        state.queueFilter = 'all';
        state.railDirty = true;
        syncQueueFilterButtons();
      }
    }
    selectWord(target.id, {
      zoomIn: true,
      centerAlways: true,
      forceRail: state.railDirty,
      scrollToChapter: chapterNum,
      instantScroll: true
    });
  }

  function jumpToFolio(surfaceId) {
    const doc = currentDoc();
    if (!doc || !doc.words.length) return;
    const primarySid = doc.surface ? doc.surface.surface_id : null;
    const surfWords = doc.words.filter(w =>
      (w.regions || []).some(r => (r.surface_id || primarySid) === surfaceId) ||
      w.surface_id === surfaceId
    );
    if (!surfWords.length) {
      switchActiveSurface(surfaceId);
      renderPolygons();
      fitToCanvas(true);
      return;
    }
    const target = (state.queueFilter === 'exceptions' ? surfWords.find(isExceptionWord) : null) || surfWords[0];
    if (state.queueFilter === 'exceptions' && !isExceptionWord(target)) {
      state.queueFilter = 'all';
      state.railDirty = true;
      syncQueueFilterButtons();
    }
    selectWord(target.id, { zoomIn: true, centerAlways: true, forceRail: state.railDirty, instantScroll: true });
  }

  function approveCleanLine() {
    const doc = currentDoc();
    const word = getActiveWord();
    if (!doc || !word) return;
    const peers = getCleanLinePeers(doc, word);
    if (!peers.length) return;

    state.lastBatchUndo = {
      witnessIdx: state.witnessIdx,
      items: peers.map(p => ({ id: p.id, provenance: clone(p.provenance) }))
    };

    const now = new Date().toISOString();
    for (const p of peers) {
      p.provenance = {
        ...p.provenance,
        method: 'human_verified',
        confidence: 1.0,
        status: 'human_verified',
        flag_reason: null,
        reviewer: 'studio-contributor',
        updated_at: now
      };
    }

    saveBatchWordEdits(doc.document_id, peers);
    state.railDirty = true;
    renderAll({ forceRail: true });

    const r0 = word.regions && word.regions[0];
    const locLabel = r0 ? `Col ${(r0.column_index ?? 0) + 1} L${(r0.line_index ?? 0) + 1}` : 'line';
    showToast(`Approved ${peers.length} MoE word${peers.length === 1 ? '' : 's'} on ${locLabel}`, {
      onUndo: undoLastBatchApprove,
      undoLabel: 'Undo'
    });
  }

  function undoLastBatchApprove() {
    const undo = state.lastBatchUndo;
    if (!undo || undo.witnessIdx !== state.witnessIdx) return;
    const entry = currentWitness();
    if (!entry) return;
    const doc = entry.doc;
    const byId = new Map(doc.words.map(w => [w.id, w]));
    const modified = [];
    for (const item of undo.items) {
      const w = byId.get(item.id);
      if (w) {
        w.provenance = clone(item.provenance);
        modified.push(w);
      }
    }
    saveBatchWordEdits(doc.document_id, modified);
    state.lastBatchUndo = null;
    state.railDirty = true;
    renderAll({ forceRail: true });
    showToast(`Restored ${modified.length} word${modified.length === 1 ? '' : 's'} to MoE consensus`);
  }

  function enterEditMode() {
    const word = getActiveWord();
    const doc = currentDoc();
    if (!word || !doc) return;
    state.mode = 'edit';
    state.editDraft = clone(word);
    state.activeRegionIdx = 0;

    if (!state.editDraft.regions || state.editDraft.regions.length === 0) {
      const starter = createStarterRegion(0.45, 0.45);
      starter.surface_id = state.activeSurfaceId || (doc.surface ? doc.surface.surface_id : undefined);
      state.editDraft.regions = [starter];
    }

    renderPolygons();
    renderInspector();
    updateEditChrome();
    focusWordOnCanvas(state.editDraft, { zoomIn: true });
    dismissHint();
  }

  function createStarterRegion(cx, cy) {
    const hw = 0.045;
    const hh = 0.022;
    const x1 = clamp01(cx - hw);
    const y1 = clamp01(cy - hh);
    const x2 = clamp01(cx + hw);
    const y2 = clamp01(cy + hh);
    const poly = [
      [round4(x1), round4(y1)],
      [round4(x2), round4(y1)],
      [round4(x2), round4(y2)],
      [round4(x1), round4(y2)]
    ];
    return {
      coord_space: 'normalized_0_1',
      polygon: poly,
      bbox: computeBBox(poly),
      line_index: 0,
      column_index: 0,
      part_index: 0
    };
  }

  function addSplitRegion() {
    if (state.mode !== 'edit' || !state.editDraft) return;
    const doc = currentDoc();
    const regions = state.editDraft.regions;
    const last = regions[regions.length - 1];
    let cx = 0.5, cy = 0.5, nextLine = 0, col = 0;
    let surfId = state.activeSurfaceId || (doc && doc.surface ? doc.surface.surface_id : undefined);
    if (last && last.bbox) {
      cx = clamp01(last.bbox[0] + last.bbox[2] / 2);
      cy = clamp01(last.bbox[1] + last.bbox[3] + 0.028);
      nextLine = (last.line_index || 0) + 1;
      col = last.column_index || 0;
      if (last.surface_id) surfId = last.surface_id;
    }
    const nr = createStarterRegion(cx, cy);
    if (surfId) nr.surface_id = surfId;
    nr.line_index = nextLine;
    nr.column_index = col;
    nr.part_index = regions.length;
    regions.push(nr);
    state.activeRegionIdx = regions.length - 1;
    renderPolygons();
    renderInspector();
    showToast('Added split region — drag handles onto wrapped ink');
  }

  function confirmEditVerified() {
    const doc = currentDoc();
    if (!doc || state.mode !== 'edit' || !state.editDraft) return;
    const idx = doc.words.findIndex(w => w.id === state.editDraft.id);
    if (idx === -1) return;

    const draft = state.editDraft;
    draft.regions.forEach((r, rIdx) => {
      r.bbox = computeBBox(r.polygon);
      if (draft.regions.length > 1) r.part_index = rIdx;
    });
    draft.provenance = {
      ...draft.provenance,
      method: 'human_verified',
      confidence: 1.0,
      status: 'human_verified',
      flag_reason: null,
      reviewer: 'studio-contributor',
      updated_at: new Date().toISOString()
    };

    doc.words[idx] = draft;
    saveWordEdit(doc.document_id, draft);

    state.mode = 'inspect';
    state.editDraft = null;
    state.railDirty = true;
    renderAll({ forceRail: true });
    showToast(`Verified ${draft.diplomatic_text || draft.id}`);
  }

  function enterFlagMode() {
    const word = getActiveWord();
    if (!word) return;
    state.mode = 'flag';
    state.flagReason = word.provenance.flag_reason || 'lacuna';
    state.flagNote = word.notes || '';
    renderPolygons();
    renderInspector();
    updateEditChrome();
  }

  function submitFlag() {
    const doc = currentDoc();
    const word = getActiveWord();
    if (!doc || !word) return;

    word.provenance = {
      ...word.provenance,
      status: 'flagged_unmatchable',
      flag_reason: state.flagReason,
      reviewer: 'studio-contributor',
      updated_at: new Date().toISOString()
    };
    word.notes = state.flagNote.trim() ? state.flagNote.trim() : word.notes;

    saveWordEdit(doc.document_id, word);
    state.mode = 'inspect';
    state.railDirty = true;
    renderAll({ forceRail: true });
    showToast(`Flagged ${word.diplomatic_text || word.id} (${state.flagReason})`);
  }

  function cancelTransientModes(opts = {}) {
    if (state.mode === 'inspect') return false;
    state.mode = 'inspect';
    state.editDraft = null;
    state.dragVertex = null;
    if (!opts.silent) {
      renderPolygons();
      renderInspector();
      updateEditChrome();
    }
    return true;
  }

  // --------------------------------------------------------------------------
  // Open-Standards Exporters & Live PR Diff
  // --------------------------------------------------------------------------

  function buildPrPatch(witnessEntry) {
    const origMap = new Map(witnessEntry.originalDoc.words.map(w => [w.id, w]));
    const changes = [];
    for (const w of witnessEntry.doc.words) {
      const o = origMap.get(w.id);
      if (!o) continue;
      const changed =
        JSON.stringify(w.regions) !== JSON.stringify(o.regions) ||
        w.scribe_hand !== o.scribe_hand ||
        w.relation !== o.relation ||
        (w.notes || null) !== (o.notes || null) ||
        w.provenance.status !== o.provenance.status ||
        (w.provenance.flag_reason || null) !== (o.provenance.flag_reason || null);
      if (changed) {
        changes.push({
          word_id: w.id,
          verse_ref: w.verse_ref,
          surface_id: getWordSurfaceId(witnessEntry.doc, w),
          canonical_word_ids: w.canonical_word_ids,
          previous_status: o.provenance.status,
          new_status: w.provenance.status,
          flag_reason: w.provenance.flag_reason || null,
          scribe_hand: w.scribe_hand,
          relation: w.relation,
          notes: w.notes || null,
          regions: w.regions,
          provenance: w.provenance
        });
      }
    }
    return {
      patch_schema: 'scripture-pixels-pr-patch/1.1',
      document_id: witnessEntry.doc.document_id,
      witness_id: witnessEntry.doc.witness.witness_id,
      surfaces_count: getSurfaces(witnessEntry.doc).length,
      surface_id: witnessEntry.doc.surface.surface_id,
      created_at: new Date().toISOString(),
      edits_count: changes.length,
      changes
    };
  }

  function generateExportOutput(format) {
    const entry = currentWitness();
    if (!entry) return { text: '', filename: 'export.json', note: '', mime: 'application/json' };
    const doc = entry.doc;
    const exp = window.ScripturePixelsExporters || window;

    if (format === 'w3c') {
      let data;
      if (typeof exp.exportW3CWebAnnotation === 'function') {
        data = exp.exportW3CWebAnnotation(doc);
      } else if (typeof exp.toW3CWebAnnotations === 'function') {
        data = exp.toW3CWebAnnotations(doc);
      } else {
        data = fallbackW3CExport(doc);
      }
      const text = typeof data === 'string' ? data : JSON.stringify(data, null, 2);
      return {
        text,
        filename: `${doc.document_id}.w3c.jsonld`,
        note: 'W3C Web Annotation (JSON-LD) · Multi-folio IIIF Canvas FragmentSelector + SvgSelector',
        mime: 'application/ld+json'
      };
    }

    if (format === 'burrito') {
      let data;
      if (typeof exp.exportScriptureBurrito === 'function') {
        data = exp.exportScriptureBurrito(doc);
      } else if (typeof exp.toScriptureBurrito === 'function') {
        data = exp.toScriptureBurrito(doc);
      } else {
        data = fallbackBurritoExport(doc);
      }
      const text = typeof data === 'string' ? data : JSON.stringify(data, null, 2);
      return {
        text,
        filename: `${doc.document_id}.burrito-alignment.json`,
        note: 'Scripture Burrito / Clear-Bible MACULA Alignment JSON',
        mime: 'application/json'
      };
    }

    if (format === 'tei') {
      let text;
      if (typeof exp.exportTeiXml === 'function') {
        text = exp.exportTeiXml(doc);
      } else if (typeof exp.exportTEIXML === 'function') {
        text = exp.exportTEIXML(doc);
      } else {
        text = fallbackTeiExport(doc);
      }
      return {
        text,
        filename: `${doc.document_id}.tei.xml`,
        note: 'TEI P5 XML (<facsimile><surface><zone> linked via @facs)',
        mime: 'application/xml'
      };
    }

    const patch = buildPrPatch(entry);
    return {
      text: JSON.stringify(patch, null, 2),
      filename: `${doc.document_id}.pr-patch.json`,
      note: patch.edits_count
        ? `${patch.edits_count} modified word${patch.edits_count === 1 ? '' : 's'} ready for GitHub PR submission`
        : 'No local edits yet — approve a line, verify, or flag any word to generate a diff patch',
      mime: 'application/json'
    };
  }

  function fallbackW3CExport(doc) {
    const surfacesById = new Map(getSurfaces(doc).map(s => [s.surface_id, s]));
    return {
      '@context': ['http://www.w3.org/ns/anno.jsonld', 'http://iiif.io/api/presentation/3/context.json'],
      id: `urn:spix:annotations:${doc.document_id}`,
      type: 'AnnotationPage',
      items: doc.words.filter(w => w.regions.length > 0).map(w => ({
        id: `urn:spix:anno:${doc.document_id}:${w.id}`,
        type: 'Annotation',
        motivation: 'linking',
        body: {
          type: 'TextualBody',
          value: w.diplomatic_text,
          format: 'text/plain',
          macula_ids: w.canonical_word_ids,
          status: w.provenance.status
        },
        target: w.regions.map(r => {
          const surf = surfacesById.get(r.surface_id) || doc.surface;
          const canvas = surf.iiif_canvas || `urn:spix:surface:${surf.surface_id}`;
          const W = surf.image_width;
          const H = surf.image_height;
          const [x, y, bw, bh] = r.bbox;
          const pts = r.polygon.map(p => `${(p[0] * W).toFixed(1)},${(p[1] * H).toFixed(1)}`).join(' ');
          return {
            source: canvas,
            selector: [
              { type: 'FragmentSelector', conformsTo: 'http://www.w3.org/TR/media-frags/', value: `xywh=percent:${(x * 100).toFixed(2)},${(y * 100).toFixed(2)},${(bw * 100).toFixed(2)},${(bh * 100).toFixed(2)}` },
              { type: 'SvgSelector', value: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}"><polygon points="${pts}"/></svg>` }
            ]
          };
        })
      }))
    };
  }

  function fallbackBurritoExport(doc) {
    return {
      format: 'scripture-burrito-alignment',
      version: '0.3.0',
      document_id: doc.document_id,
      witness_id: doc.witness.witness_id,
      groups: doc.words.map(w => ({
        id: w.id,
        verse_ref: w.verse_ref,
        sources: w.canonical_word_ids,
        targets: [{ token_id: w.id, diplomatic_text: w.diplomatic_text, regions: w.regions }],
        provenance: w.provenance
      }))
    };
  }

  function fallbackTeiExport(doc) {
    const surfaces = getSurfaces(doc);
    const surfacesById = new Map(surfaces.map(s => [s.surface_id, s]));
    const zonesBySurface = new Map(surfaces.map(s => [s.surface_id, []]));
    const tokens = [];
    for (const w of doc.words) {
      const facsIds = [];
      w.regions.forEach((r, idx) => {
        const surf = surfacesById.get(r.surface_id) || doc.surface;
        const zId = `z_${w.id}_${idx}`;
        facsIds.push(`#${zId}`);
        const pts = r.polygon.map(p => `${Math.round(p[0] * surf.image_width)},${Math.round(p[1] * surf.image_height)}`).join(' ');
        if (!zonesBySurface.has(surf.surface_id)) zonesBySurface.set(surf.surface_id, []);
        zonesBySurface.get(surf.surface_id).push(`      <zone xml:id="${zId}" points="${pts}"/>`);
      });
      const facsAttr = facsIds.length ? ` facs="${facsIds.join(' ')}"` : '';
      tokens.push(`      <w xml:id="${escapeHtml(w.id)}"${facsAttr} corresp="${escapeHtml((w.canonical_word_ids || []).join(' '))}">${escapeHtml(w.diplomatic_text)}</w>`);
    }
    const surfaceBlocks = surfaces.map(s =>
      `    <surface xml:id="${escapeHtml(s.surface_id)}" ulx="0" uly="0" lrx="${s.image_width}" lry="${s.image_height}">\n${(zonesBySurface.get(s.surface_id) || []).join('\n')}\n    </surface>`
    ).join('\n');
    return `<?xml version="1.0" encoding="UTF-8"?>\n<TEI xmlns="http://www.tei-c.org/ns/1.0">\n  <teiHeader>\n    <fileDesc><titleStmt><title>${escapeHtml(doc.witness.name)} (${escapeHtml(doc.surface.folio)})</title></titleStmt></fileDesc>\n  </teiHeader>\n  <facsimile>\n${surfaceBlocks}\n  </facsimile>\n  <text>\n    <body>\n      <ab>\n${tokens.join('\n')}\n      </ab>\n    </body>\n  </text>\n</TEI>`;
  }

  function renderExportDrawer() {
    const entry = currentWitness();
    if (!entry) return;
    const exp = window.ScripturePixelsExporters || window;
    const { text, note } = generateExportOutput(state.exportFormat);
    const bytes = new Blob([text]).size;
    let validTag = '';
    if (typeof exp.validateSpix === 'function') {
      const errs = exp.validateSpix(entry.doc);
      validTag = errs.length === 0 ? ' · Schema valid' : ` · ${errs.length} schema issue(s)`;
    }
    const surfaces = getSurfaces(entry.doc);
    const folioSummary = surfaces.length > 1 ? `${surfaces.length} folios` : entry.doc.surface.folio;
    els.exportDrawerSubtitle.textContent = `${entry.doc.witness.name} · ${folioSummary} (${entry.doc.license}${validTag})`;
    els.exportFormatNote.textContent = note;
    els.exportSizeBadge.textContent = bytes >= 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${bytes} B`;
    els.exportCodeOutput.textContent = text;
  }

  function openExportDrawer() {
    document.body.appendChild(els.exportBackdrop);
    els.exportBackdrop.classList.add('is-open');
    renderExportDrawer();
  }

  function closeExportDrawer() {
    els.exportBackdrop.classList.remove('is-open');
  }

  function openGuideModal() {
    document.body.appendChild(els.guideBackdrop);
    els.guideBackdrop.classList.add('is-open');
  }

  function closeGuideModal() {
    els.guideBackdrop.classList.remove('is-open');
  }

  function setMobileTab(tab) {
    els.sideRail.setAttribute('data-mobile-tab', tab);
    document.querySelectorAll('.mobile-rail-tab').forEach(btn => {
      const active = btn.getAttribute('data-mobile-panel') === tab;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', String(active));
    });
  }

  function dismissHint() {
    if (els.canvasHintCue) {
      els.canvasHintCue.classList.add('is-dismissed');
      try { localStorage.setItem(HINT_KEY, '1'); } catch (_) {}
    }
  }

  // --------------------------------------------------------------------------
  // Event Wiring
  // --------------------------------------------------------------------------

  function wireInspectorEvents() {
    const prevBtn = document.getElementById('prevWordBtn');
    const nextBtn = document.getElementById('nextWordBtn');
    if (prevBtn) prevBtn.addEventListener('click', () => stepWord(-1));
    if (nextBtn) nextBtn.addEventListener('click', () => stepWord(1));

    const startEditBtn = document.getElementById('startEditBtn');
    const startFlagBtn = document.getElementById('startFlagBtn');
    const approveLineBtn = document.getElementById('approveLineBtn');
    if (startEditBtn) startEditBtn.addEventListener('click', enterEditMode);
    if (startFlagBtn) startFlagBtn.addEventListener('click', enterFlagMode);
    if (approveLineBtn) approveLineBtn.addEventListener('click', approveCleanLine);

    const confirmVerifyBtn = document.getElementById('confirmVerifyBtn');
    const cancelEditBtn = document.getElementById('cancelEditBtn');
    if (confirmVerifyBtn) confirmVerifyBtn.addEventListener('click', confirmEditVerified);
    if (cancelEditBtn) cancelEditBtn.addEventListener('click', () => cancelTransientModes());

    const editHandSelect = document.getElementById('editHandSelect');
    const editRelationSelect = document.getElementById('editRelationSelect');
    const editNoteInput = document.getElementById('editNoteInput');
    if (editHandSelect) editHandSelect.addEventListener('change', e => {
      if (state.editDraft) state.editDraft.scribe_hand = e.target.value;
    });
    if (editRelationSelect) editRelationSelect.addEventListener('change', e => {
      if (state.editDraft) state.editDraft.relation = e.target.value;
    });
    if (editNoteInput) editNoteInput.addEventListener('input', e => {
      if (state.editDraft) state.editDraft.notes = e.target.value || null;
    });

    document.querySelectorAll('[data-remove-region]').forEach(btn => {
      btn.addEventListener('click', () => {
        if (!state.editDraft) return;
        const rIdx = Number(btn.getAttribute('data-remove-region'));
        if (state.editDraft.regions.length > 1) {
          state.editDraft.regions.splice(rIdx, 1);
          state.activeRegionIdx = Math.max(0, Math.min(state.activeRegionIdx, state.editDraft.regions.length - 1));
          renderPolygons();
          renderInspector();
        }
      });
    });

    const flagGroup = document.getElementById('flagReasonsGroup');
    if (flagGroup) {
      flagGroup.querySelectorAll('input[name="flagReason"]').forEach(radio => {
        radio.addEventListener('change', e => {
          state.flagReason = e.target.value;
          flagGroup.querySelectorAll('.flag-option').forEach(opt => {
            opt.classList.toggle('is-selected', opt.querySelector('input').checked);
          });
        });
      });
    }
    const flagNoteInput = document.getElementById('flagNoteInput');
    if (flagNoteInput) flagNoteInput.addEventListener('input', e => { state.flagNote = e.target.value; });

    const submitFlagBtn = document.getElementById('submitFlagBtn');
    const cancelFlagBtn = document.getElementById('cancelFlagBtn');
    if (submitFlagBtn) submitFlagBtn.addEventListener('click', submitFlag);
    if (cancelFlagBtn) cancelFlagBtn.addEventListener('click', () => cancelTransientModes());
  }

  function wireGlobalEvents() {
    els.witnessSelect.addEventListener('change', e => {
      selectWitness(Number(e.target.value));
    });

    els.progressJumpBtn.addEventListener('click', jumpToNextUnverified);
    if (els.prevExceptionBtn) els.prevExceptionBtn.addEventListener('click', () => stepException(-1));
    if (els.nextExceptionBtn) els.nextExceptionBtn.addEventListener('click', () => stepException(1));
    els.openExportBtn.addEventListener('click', openExportDrawer);
    els.closeExportBtn.addEventListener('click', closeExportDrawer);
    els.openGuideBtn.addEventListener('click', openGuideModal);
    els.closeGuideBtn.addEventListener('click', closeGuideModal);
    els.dismissHintBtn.addEventListener('click', dismissHint);
    els.addRegionBtn.addEventListener('click', addSplitRegion);

    // Queue filter toggle (All | Exceptions Only)
    [els.filterAllBtn, els.filterExceptionsBtn].forEach(btn => {
      if (!btn) return;
      btn.addEventListener('click', () => {
        const nextFilter = btn.getAttribute('data-queue-filter');
        if (nextFilter === state.queueFilter) return;
        state.queueFilter = nextFilter;
        state.railDirty = true;
        syncQueueFilterButtons();
        renderAll({ forceRail: true });
        if (nextFilter === 'exceptions') {
          const active = getActiveWord();
          if (!isExceptionWord(active)) {
            stepException(1);
          }
        }
      });
    });

    // Chapter pills delegation
    if (els.chapterPills) {
      els.chapterPills.addEventListener('click', e => {
        const pill = e.target.closest('.chapter-pill');
        if (!pill) return;
        jumpToChapter(Number(pill.getAttribute('data-chapter')));
      });
    }

    // Folio dropdown
    if (els.folioSelect) {
      els.folioSelect.addEventListener('change', e => {
        jumpToFolio(e.target.value);
      });
    }

    // Backdrop click closes modal/drawer
    els.exportBackdrop.addEventListener('click', e => {
      if (e.target === els.exportBackdrop) closeExportDrawer();
    });
    els.guideBackdrop.addEventListener('click', e => {
      if (e.target === els.guideBackdrop) closeGuideModal();
    });

    // Export tabs & actions
    document.querySelectorAll('.drawer-tab').forEach(tab => {
      tab.addEventListener('click', () => {
        state.exportFormat = tab.getAttribute('data-export-format');
        document.querySelectorAll('.drawer-tab').forEach(t => {
          const active = t === tab;
          t.classList.toggle('is-active', active);
          t.setAttribute('aria-selected', String(active));
        });
        renderExportDrawer();
      });
    });

    els.copyExportBtn.addEventListener('click', async () => {
      const { text } = generateExportOutput(state.exportFormat);
      try {
        await navigator.clipboard.writeText(text);
        showToast('Copied export to clipboard');
      } catch (_) {
        showToast('Select and copy from preview box');
      }
    });

    els.downloadExportBtn.addEventListener('click', () => {
      const { text, filename, mime } = generateExportOutput(state.exportFormat);
      const blob = new Blob([text], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(`Downloaded ${filename}`);
    });

    els.resetSessionBtn.addEventListener('click', () => {
      const entry = currentWitness();
      if (!entry) return;
      cancelTransientModes({ silent: true });
      entry.doc = clone(entry.originalDoc);
      const all = loadStoredEdits();
      delete all[entry.doc.document_id];
      try { localStorage.setItem(STORAGE_KEY, JSON.stringify(all)); } catch (_) {}
      state.lastBatchUndo = null;
      state.railDirty = true;
      renderAll({ forceRail: true });
      renderExportDrawer();
      showToast('Restored original witness alignments');
    });

    // Overlay visibility segmented toggle
    document.querySelectorAll('[data-overlay]').forEach(btn => {
      btn.addEventListener('click', () => {
        state.overlayMode = btn.getAttribute('data-overlay');
        document.querySelectorAll('[data-overlay]').forEach(b => b.classList.toggle('is-active', b === btn));
        renderPolygons();
      });
    });

    // Zoom buttons
    els.zoomInBtn.addEventListener('click', () => zoomAtPoint(1.25, undefined, undefined, true));
    els.zoomOutBtn.addEventListener('click', () => zoomAtPoint(0.8, undefined, undefined, true));
    els.zoomFitBtn.addEventListener('click', () => fitToCanvas(true));
    els.zoomFocusBtn.addEventListener('click', () => {
      const w = getActiveWord();
      if (w) focusWordOnCanvas(w, { zoomIn: true, centerAlways: true });
    });

    // Mobile rail tabs
    document.querySelectorAll('.mobile-rail-tab').forEach(btn => {
      btn.addEventListener('click', () => setMobileTab(btn.getAttribute('data-mobile-panel')));
    });

    // Unified Search
    els.wordSearchInput.addEventListener('input', e => {
      state.searchQuery = e.target.value;
      els.searchClearBtn.classList.toggle('is-visible', !!state.searchQuery);
      state.railDirty = true;
      renderReadingRail();
      state.railDirty = false;
    });
    els.wordSearchInput.addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        const doc = currentDoc();
        if (!doc) return;
        const pool = state.queueFilter === 'exceptions' ? doc.words.filter(isExceptionWord) : doc.words;
        const firstMatch = pool.find(w => wordMatchesSearch(w, state.searchQuery));
        if (firstMatch) selectWord(firstMatch.id, { zoomIn: true });
      }
    });
    els.searchClearBtn.addEventListener('click', () => {
      state.searchQuery = '';
      els.wordSearchInput.value = '';
      els.searchClearBtn.classList.remove('is-visible');
      state.railDirty = true;
      renderReadingRail();
      state.railDirty = false;
    });

    // Reading rail delegation (click & hover)
    els.readingScroll.addEventListener('click', e => {
      const btn = e.target.closest('.word-token');
      if (!btn) return;
      selectWord(btn.getAttribute('data-word-id'), { switchMobileInspector: true });
    });

    els.readingScroll.addEventListener('mouseover', e => {
      const btn = e.target.closest('.word-token');
      const wId = btn ? btn.getAttribute('data-word-id') : null;
      if (wId !== state.hoveredWordId) {
        state.hoveredWordId = wId;
        syncHoverClasses();
      }
    });

    els.readingScroll.addEventListener('mouseleave', () => {
      if (state.hoveredWordId) {
        state.hoveredWordId = null;
        syncHoverClasses();
      }
    });

    // Canvas pan, zoom, vertex editing & polygon interaction
    els.canvasStage.addEventListener('wheel', e => {
      e.preventDefault();
      dismissHint();
      const factor = e.deltaY < 0 ? 1.12 : 0.89;
      zoomAtPoint(factor, e.clientX, e.clientY, false);
    }, { passive: false });

    els.canvasStage.addEventListener('pointerdown', e => {
      if (e.target.closest('.canvas-controls, .canvas-caption, .canvas-hint-cue, .canvas-edit-bar')) return;
      dismissHint();

      // Vertex drag in edit mode
      const vertexEl = e.target.closest('.edit-vertex');
      if (vertexEl && state.mode === 'edit' && state.editDraft) {
        e.stopPropagation();
        const rIdx = Number(vertexEl.getAttribute('data-region-idx'));
        const vIdx = Number(vertexEl.getAttribute('data-vertex-idx'));
        state.activeRegionIdx = rIdx;
        state.dragVertex = { regionIdx: rIdx, vertexIdx: vIdx };
        els.canvasStage.setPointerCapture(e.pointerId);
        return;
      }

      // Midpoint click to insert vertex
      const midEl = e.target.closest('.edit-midpoint');
      if (midEl && state.mode === 'edit' && state.editDraft) {
        e.stopPropagation();
        const rIdx = Number(midEl.getAttribute('data-region-idx'));
        const insertIdx = Number(midEl.getAttribute('data-insert-idx'));
        const poly = state.editDraft.regions[rIdx].polygon;
        const pPrev = poly[(insertIdx - 1 + poly.length) % poly.length];
        const pNext = poly[insertIdx % poly.length];
        const newPt = [round4((pPrev[0] + pNext[0]) / 2), round4((pPrev[1] + pNext[1]) / 2)];
        poly.splice(insertIdx, 0, newPt);
        state.activeRegionIdx = rIdx;
        state.dragVertex = { regionIdx: rIdx, vertexIdx: insertIdx };
        renderPolygons();
        els.canvasStage.setPointerCapture(e.pointerId);
        return;
      }

      // Dragging active editing polygon moves whole region
      const polyEl = e.target.closest('.word-poly.is-editing');
      if (polyEl && state.mode === 'edit' && state.editDraft) {
        e.stopPropagation();
        const rIdx = Number(polyEl.getAttribute('data-region-idx'));
        state.activeRegionIdx = rIdx;
        state.dragVertex = {
          regionIdx: rIdx,
          moveAll: true,
          startNorm: clientToNormalized(e.clientX, e.clientY),
          origPoly: clone(state.editDraft.regions[rIdx].polygon)
        };
        els.canvasStage.setPointerCapture(e.pointerId);
        return;
      }

      // Pan start (capture clicked polygon id before setPointerCapture retargets pointerup)
      const clickedPoly = e.target.closest('.word-poly');
      state.isPanning = true;
      state.panMoved = false;
      state.panStart = {
        x: e.clientX,
        y: e.clientY,
        camX: state.cam.x,
        camY: state.cam.y,
        downWordId: clickedPoly ? clickedPoly.getAttribute('data-word-id') : null
      };
      els.canvasStage.classList.add('is-panning');
      els.canvasStage.setPointerCapture(e.pointerId);
    });

    els.canvasStage.addEventListener('pointermove', e => {
      if (state.dragVertex && state.mode === 'edit' && state.editDraft) {
        const norm = clientToNormalized(e.clientX, e.clientY);
        const region = state.editDraft.regions[state.dragVertex.regionIdx];
        if (!region) return;
        if (state.dragVertex.moveAll) {
          const dx = norm[0] - state.dragVertex.startNorm[0];
          const dy = norm[1] - state.dragVertex.startNorm[1];
          region.polygon = state.dragVertex.origPoly.map(p => [round4(clamp01(p[0] + dx)), round4(clamp01(p[1] + dy))]);
        } else {
          region.polygon[state.dragVertex.vertexIdx] = [round4(norm[0]), round4(norm[1])];
        }
        region.bbox = computeBBox(region.polygon);
        renderPolygons();
        return;
      }

      if (state.isPanning) {
        const dx = e.clientX - state.panStart.x;
        const dy = e.clientY - state.panStart.y;
        if (Math.abs(dx) > 3 || Math.abs(dy) > 3) {
          state.panMoved = true;
        }
        state.cam.x = state.panStart.camX + dx;
        state.cam.y = state.panStart.camY + dy;
        applyCamera(false);
      }
    });

    els.canvasStage.addEventListener('pointerup', e => {
      if (els.canvasStage.hasPointerCapture && els.canvasStage.hasPointerCapture(e.pointerId)) {
        try { els.canvasStage.releasePointerCapture(e.pointerId); } catch (_) {}
      }
      if (state.dragVertex) {
        state.dragVertex = null;
        renderInspector();
        return;
      }
      if (state.isPanning) {
        state.isPanning = false;
        els.canvasStage.classList.remove('is-panning');
        if (!state.panMoved) {
          const wId = state.panStart.downWordId || (e.target.closest('.word-poly')?.getAttribute('data-word-id') || null);
          if (wId) selectWord(wId, { panCanvas: false, switchMobileInspector: true });
        }
      }
    });

    els.polygonLayer.addEventListener('dblclick', e => {
      const vertexEl = e.target.closest('.edit-vertex');
      if (!vertexEl || state.mode !== 'edit' || !state.editDraft) return;
      const rIdx = Number(vertexEl.getAttribute('data-region-idx'));
      const vIdx = Number(vertexEl.getAttribute('data-vertex-idx'));
      const region = state.editDraft.regions[rIdx];
      if (region && region.polygon.length > 3) {
        region.polygon.splice(vIdx, 1);
        region.bbox = computeBBox(region.polygon);
        renderPolygons();
        renderInspector();
      }
    });

    els.polygonLayer.addEventListener('mouseover', e => {
      const polyEl = e.target.closest('.word-poly');
      const wId = polyEl ? polyEl.getAttribute('data-word-id') : null;
      if (wId !== state.hoveredWordId) {
        state.hoveredWordId = wId;
        syncHoverClasses();
      }
    });

    els.polygonLayer.addEventListener('mouseleave', () => {
      if (state.hoveredWordId) {
        state.hoveredWordId = null;
        syncHoverClasses();
      }
    });

    // Layered Escape & Keyboard Ergonomics (P9)
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        if (els.guideBackdrop.classList.contains('is-open')) {
          closeGuideModal();
          return;
        }
        if (els.exportBackdrop.classList.contains('is-open')) {
          closeExportDrawer();
          return;
        }
        if (state.mode === 'flag' || state.mode === 'edit') {
          cancelTransientModes();
          return;
        }
        if (state.searchQuery) {
          state.searchQuery = '';
          els.wordSearchInput.value = '';
          els.searchClearBtn.classList.remove('is-visible');
          state.railDirty = true;
          renderReadingRail();
          state.railDirty = false;
        }
        return;
      }

      const tag = document.activeElement ? document.activeElement.tagName : '';
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;

      if (e.key === '[') { e.preventDefault(); stepException(-1); }
      else if (e.key === ']') { e.preventDefault(); stepException(1); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); stepWord(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); stepWord(1); }
      else if (e.key === 'n' || e.key === 'N') { jumpToNextUnverified(); }
      else if (e.key === 'e' || e.key === 'E') { if (state.mode === 'inspect') enterEditMode(); }
      else if (e.key === 'f' || e.key === 'F') { if (state.mode === 'inspect') enterFlagMode(); }
      else if (e.key === 'z' || e.key === 'Z') {
        const w = getActiveWord();
        if (w) focusWordOnCanvas(w, { zoomIn: true, centerAlways: true });
      }
      else if (e.key === '0') { fitToCanvas(true); }
      else if (e.key === '+' || e.key === '=') { zoomAtPoint(1.2, undefined, undefined, true); }
      else if (e.key === '-') { zoomAtPoint(0.83, undefined, undefined, true); }
      else if (e.key === '?') { openGuideModal(); }
    });

    window.addEventListener('resize', () => {
      const entry = currentWitness();
      const sBbox = entry && entry.surfaceFocusBboxes && state.activeSurfaceId
        ? entry.surfaceFocusBboxes[state.activeSurfaceId]
        : null;
      if (sBbox) {
        fitToBox(sBbox, false);
      } else if (entry && entry.defaultFocusBbox) {
        fitToBox(entry.defaultFocusBbox, false);
      } else {
        fitToCanvas(false);
      }
    });
  }

  function syncHoverClasses() {
    els.readingScroll.querySelectorAll('.word-token').forEach(el => {
      el.classList.toggle('is-hovered', el.getAttribute('data-word-id') === state.hoveredWordId);
    });
    els.polygonLayer.querySelectorAll('.word-poly').forEach(el => {
      el.classList.toggle('is-hovered', el.getAttribute('data-word-id') === state.hoveredWordId);
    });
  }

  // --------------------------------------------------------------------------
  // Boot
  // --------------------------------------------------------------------------

  document.addEventListener('DOMContentLoaded', () => {
    cacheDom();
    try {
      if (localStorage.getItem(HINT_KEY) === '1' && els.canvasHintCue) {
        els.canvasHintCue.classList.add('is-dismissed');
      }
    } catch (_) {}
    wireGlobalEvents();
    initData();
  });
})();
