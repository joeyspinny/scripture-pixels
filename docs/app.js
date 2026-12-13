/* ==========================================================================
   Scripture Pixels — Editorial Monograph Interactivity
   Strict adherence to UX P1-P9:
   - Deterministic state transitions (no flickering loops)
   - Viewport-anchored lightbox with Escape dismissal & focus restoration
   - Clean progressive disclosure & copyable live technical specimens
   ========================================================================== */

(function () {
  'use strict';

  const DATA = window.SPIX_OVERVIEW_DATA || {};

  // --------------------------------------------------------------------------
  // 1. Existing Landscape Matrix (2026) + Granularity Spectrum
  // --------------------------------------------------------------------------
  const LANDSCAPE_ITEMS = [
    {
      id: 'masoretica',
      name: 'Masoretica',
      sub: '100+ Hebrew Masoretic codices',
      category: 'paleo',
      categoryLabel: 'Digital Paleography & HTR',
      granularity: { folio: 'paleo', verse: 'paleo', line: 'paleo', word: 'none', char: 'none' },
      summary: 'Publishes open machine-readable transcriptions and structural regions across over 100 medieval Hebrew codices using BiblIA/Kraken line models and TEI encoding.',
      techStack: 'Kraken / BiblIA HTR · TEI XML · IIIF',
      coverage: '100+ Masoretic codices (Hebrew Bible)',
      outputFormat: 'TEI XML + verse/line rectangular coordinates',
      gap: 'Segments verses and text lines, but stops short of individual word polygons bound to canonical MACULA morpheme IDs.'
    },
    {
      id: 'sqe',
      name: 'Scripta Qumranica Electronica (SQE)',
      sub: 'Dead Sea Scrolls (IAA IIIF)',
      category: 'paleo',
      categoryLabel: 'Digital Paleography & Epigraphy',
      granularity: { folio: 'paleo', verse: 'paleo', line: 'paleo', word: 'partial', char: 'paleo' },
      summary: 'Deep epigraphic workbench built on Israel Antiquities Authority IIIF imagery, modeling individual sign/letter polygons, fragment joins, and reconstructed scroll layouts.',
      techStack: 'IAA IIIF · Custom Epigraphic Graph · Sign ROI polygons',
      coverage: 'Dead Sea Scrolls (Judean Desert corpus)',
      outputFormat: 'SQE Sign/Artifact JSON & GraphQL API',
      gap: 'Focused exclusively on Qumran fragments with character-level sign ROIs; does not index Masoretic codices, Greek NT witnesses, or Scripture Burrito alignments.'
    },
    {
      id: 'sinaiticus',
      name: 'Codex Sinaiticus Project',
      sub: 'Single 4th-century codex',
      category: 'paleo',
      categoryLabel: 'Digital Paleography (Legacy Monograph)',
      granularity: { folio: 'paleo', verse: 'paleo', line: 'paleo', word: 'none', char: 'none' },
      summary: 'Landmark 2009 digital reunification of Codex Sinaiticus across four holding libraries with scholarly transcription, corrector notes, and a custom web viewer.',
      techStack: 'Bespoke 2000s XML · Custom tile viewer',
      coverage: '1 codex (Sinaiticus, 01 / א)',
      outputFormat: 'Bespoke TEI-derived XML + proprietary viewer bindings',
      gap: 'Preceded modern IIIF/W3C Web Annotations and MACULA IDs; lacks portable word-level polygons usable across translation tooling.'
    },
    {
      id: 'ntvmr-csntm',
      name: 'INTF / NTVMR & CSNTM',
      sub: '5,800+ Greek NT manuscripts',
      category: 'paleo',
      categoryLabel: 'Digital Paleography & Textual Criticism',
      granularity: { folio: 'paleo', verse: 'paleo', line: 'none', word: 'none', char: 'none' },
      summary: 'The authoritative registry and imaging archive for Greek New Testament witnesses, uniting Gregory-Aland cataloging, folio/verse indexing, and TEI transcriptions.',
      techStack: 'NTVMR · IIIF · TEI P5 Transcriptions',
      coverage: '5,800+ Greek NT manuscripts',
      outputFormat: 'Folio/page-verse index + TEI transcription XML',
      gap: 'Indexes folios down to chapter/verse boundaries; does not provide line or word-level pixel polygons on the scriptio continua ink.'
    },
    {
      id: 'midrash',
      name: 'ERC MiDRASH',
      sub: '~30,000 medieval Hebrew MSS',
      category: 'paleo',
      categoryLabel: 'Computational Paleography & HTR',
      granularity: { folio: 'paleo', verse: 'none', line: 'paleo', word: 'none', char: 'none' },
      summary: 'Large-scale European Research Council initiative training Kraken, eScriptorium, and BiblIA recognition models across ~30,000 medieval Hebrew manuscripts.',
      techStack: 'eScriptorium · Kraken · BiblIA · IIIF',
      coverage: '~30,000 medieval Hebrew manuscripts (rabbinic & biblical)',
      outputFormat: 'ALTO / PAGE XML baseline & line polygons + HTR text',
      gap: 'Delivers breakthrough line segmentation and transcription across vast corpora, without canonical biblical word-ID alignment.'
    },
    {
      id: 'macula-burrito',
      name: 'Clear-Bible MACULA / Scripture Burrito / unfoldingWord',
      sub: 'Canonical BCVWW word IDs',
      category: 'tech',
      categoryLabel: 'Bible Translation Technology',
      granularity: { folio: 'none', verse: 'tech', line: 'none', word: 'tech', char: 'none' },
      summary: 'Provides open, richly annotated Hebrew and Greek linguistic trees, canonical BCVWW word IDs (Book-Chapter-Verse-Word-subWord), and standardized translation alignment containers.',
      techStack: 'MACULA XML/TSV · Scripture Burrito JSON · unfoldingWord',
      coverage: '100% canonical OT & NT (linguistic editions)',
      outputFormat: 'Canonical word IDs, glosses, syntax trees, alignment JSON',
      gap: 'Operates purely on critical/canonical text editions; possesses no coordinate layer pointing back to physical ink on ancient manuscripts.'
    },
    {
      id: 'scripture-pixels',
      name: 'Scripture Pixels (This Bridge)',
      sub: 'OT + NT Word-Pixel Bridge',
      category: 'bridge',
      categoryLabel: 'Open Standoff Bridge Standard',
      granularity: { folio: 'bridge', verse: 'bridge', line: 'bridge', word: 'bridge', char: 'none' },
      summary: 'Connects institutional IIIF canvases and HTR forced-alignment polygons directly to Clear-Bible MACULA BCVWW IDs, exporting simultaneously to W3C Web Annotations, Scripture Burrito, and TEI XML.',
      techStack: 'IIIF · Kraken/CTC Forced Align · .spix.json · W3C / Burrito / TEI',
      coverage: 'Phase 1: 8 anchor witnesses covering 100% of OT + NT',
      outputFormat: '.spix.json + W3C JSON-LD + Scripture Burrito + TEI XML',
      gap: 'Fills the exact missing layer: resolution-independent word polygons (including split line-wraps & morpheme arrays) verified by open community review.'
    }
  ];

  // --------------------------------------------------------------------------
  // 2. Five-Layer Architecture Nodes (Hydrated dynamically with real snippets)
  // --------------------------------------------------------------------------
  function buildArchitectureLayers() {
    const snippets = DATA.snippets || {};
    return [
      {
        id: 'layer-1',
        step: 'LAYER 01',
        shortTitle: 'Holding Institutions',
        shortTech: 'IIIF Manifests & Canvases',
        title: 'Holding Institutions via IIIF',
        prose: 'Libraries retain canonical ownership, image hosting, and rights statements. Scripture Pixels consumes standard IIIF Presentation manifests and Image API services without copying or redistributing restricted photography.',
        contracts: [
          { key: 'Input', val: 'Vatican DigiVatLib, British Library, Bodleian, IAA, Internet Archive' },
          { key: 'Protocol', val: 'IIIF Presentation API (Manifest / Canvas URI) + Image API' },
          { key: 'Copyright', val: 'Zero re-hosting required; standoff references preserve provenance' },
          { key: 'Consumers', val: 'Pipeline ingestors, Studio canvas viewer, W3C target URIs' }
        ],
        tabs: [
          {
            label: 'Surface Record',
            filename: 'surface_iiif_binding.json',
            code: snippets.surfaceRecord || '{\n  "surface_id": "leningrad_001r",\n  "iiif_manifest": "https://iiif.example.org/leningrad/manifest.json",\n  "iiif_canvas": "https://iiif.example.org/leningrad/canvas/f001r",\n  "copyright_note": "Standoff coordinates only; image remains hosted by holding archive."\n}'
          }
        ]
      },
      {
        id: 'layer-2',
        step: 'LAYER 02',
        shortTitle: '4-Expert MoE Pipeline',
        shortTech: 'SNR · CTC/DP · Blind VLM · Judge',
        title: '4-Expert Mixture-of-Experts Forced Alignment',
        prose: 'Because biblical manuscripts preserve known canonical texts, alignment replaces open-ended OCR with constrained path-finding across four orthogonal experts: layout/ink-contrast SNR, script-specialist CTC/DP alignment, a blind diplomatic Gemini strip reader, and a guided anomaly judge invoked only on disagreements.',
        contracts: [
          { key: 'Expert 1 (SNR)', val: '3-column gutter & ruling-grid lattice + Sauvola ink-contrast SNR' },
          { key: 'Expert 2 (Align)', val: 'Kraken CTC / proportional ink-mass DP over MACULA BCVWW text' },
          { key: 'Expert 3 (Blind)', val: 'Gemini overlapping 5-line strips + Paleographic Few-Shot Sheet (zero verse hints)' },
          { key: 'Expert 4 (Judge)', val: 'Classifies disagreements into clean_match, nomen_sacrum, stain_uncertain, or variant' }
        ],
        tabs: [
          {
            label: 'Pilot Batch Metrics',
            filename: 'data/pilot_1john/pilot_metrics.json',
            code: snippets.pipelineSummary || '{\n  "method": "moe_consensus_v1",\n  "status": "Awaiting real pipeline metrics..."\n}'
          }
        ]
      },
      {
        id: 'layer-3',
        step: 'LAYER 03',
        shortTitle: 'Canonical Bridge',
        shortTech: '.spix.json v1.1.0 + MACULA',
        title: 'Canonical Bridge Schema (.spix.json v1.1.0)',
        prose: 'The core data contract binds normalized 0..1 ink polygons across single or multi-folio books (surfaces[] + regions[].surface_id) to Clear-Bible MACULA BCVWW IDs, while recording full 4-Expert provenance.experts telemetry and moe_consensus / needs_review routing.',
        contracts: [
          { key: 'Schema', val: 'JSON Schema Draft 2020-12 v1.1.0 (backward-compatible with v1.0.0)' },
          { key: 'Word IDs', val: 'MACULA BCVWW (e.g. o01001001001, n62001001001)' },
          { key: 'MoE Telemetry', val: 'provenance.experts (layout_snr, aligner_score, vlm_blind_text, judge_verdict)' },
          { key: 'Multi-Folio', val: 'Root surfaces[] + regions[].surface_id + root batch_metrics' }
        ],
        tabs: [
          {
            label: 'v1.1.0 MoE Word',
            filename: 'data/pilot_1john/vaticanus_1jn_complete.spix.json (excerpt)',
            code: snippets.spixWord || '{\n  "id": "vat_1jn_1_1_w1",\n  "verse_ref": "1JN 1:1",\n  "canonical_word_ids": ["n62001001001"]\n}'
          },
          {
            label: 'Schema v1.1.0',
            filename: 'spec/schema.json (excerpt)',
            code: snippets.schemaExcerpt || '{\n  "$schema": "https://json-schema.org/draft/2020-12/schema",\n  "title": "Scripture Pixels Alignment Document"\n}'
          }
        ]
      },
      {
        id: 'layer-4',
        step: 'LAYER 04',
        shortTitle: 'Exception Flywheel',
        shortTech: 'Studio Queue + GitHub PRs',
        title: 'Exception-First Verification Flywheel',
        prose: 'Instead of forcing scholars to manually inspect clean lines, the Consensus Gate ships ~90% zero-shot (rising to 95–98% with 1-folio scribe adaptation) Day-1 as moe_consensus while routing the flagged philological tail (needs_review) into Scripture Pixels Studio with Expert 3 & 4 diagnostics and an honest escape hatch.',
        contracts: [
          { key: 'Day-1 Clean', val: 'tier1_consensus -> status: "moe_consensus" (zero human touch)' },
          { key: 'Exception Queue', val: 'tier2_anomaly & tier3_philological -> status: "needs_review"' },
          { key: 'Escape Hatch', val: 'flagged_unmatchable (lacuna, damage, variant_omission, unclear_ink)' },
          { key: 'Contribution', val: 'Deterministic JSON patch diffs submitted via GitHub PRs' }
        ],
        tabs: [
          {
            label: 'PR Patch Diff',
            filename: 'patches/vaticanus_1jn_exception_verify.json',
            code: snippets.prPatch || '{\n  "witness_id": "codex_vaticanus",\n  "word_updates": []\n}'
          }
        ]
      },
      {
        id: 'layer-5',
        step: 'LAYER 05',
        shortTitle: 'Dual-Bridge Outputs',
        shortTech: 'W3C · Burrito · TEI XML',
        title: 'Dual-Bridge Open Outputs (CC0 / CC BY 4.0)',
        prose: 'Both Python CLI (export_all.py) and browser JS (browser_exporters.js) deterministically compile single-folio and multi-folio v1.1.0 .spix.json books into three downstream standards—resolving each region surface_id to its exact IIIF Canvas URI and preserving consensus_tier provenance.',
        contracts: [
          { key: 'W3C JSON-LD', val: 'Web Annotation targeting exact IIIF Canvas URI + consensus_tier metadata' },
          { key: 'Burrito JSON', val: 'Clear-Bible / Scripture Burrito canonical word-to-region alignment' },
          { key: 'TEI XML', val: 'Multi-surface <facsimile><surface xml:id="..."><zone/></surface> + @facs' },
          { key: 'Archiving', val: 'CC0 / CC BY 4.0 datasets versioned with Zenodo DOIs' }
        ],
        tabs: [
          {
            label: 'W3C JSON-LD',
            filename: 'data/pilot_1john/exports/*.w3c.jsonld',
            code: snippets.w3c || '// Waiting for real W3C export snippet'
          },
          {
            label: 'Scripture Burrito',
            filename: 'data/pilot_1john/exports/*.burrito.json',
            code: snippets.burrito || '// Waiting for real Scripture Burrito export snippet'
          },
          {
            label: 'TEI XML',
            filename: 'data/pilot_1john/exports/*.tei.xml',
            code: snippets.tei || '<!-- Waiting for real TEI XML export snippet -->'
          }
        ]
      }
    ];
  }

  // --------------------------------------------------------------------------
  // 3. State & DOM References
  // --------------------------------------------------------------------------
  let selectedLandscapeId = 'scripture-pixels';
  let activeFilter = 'all';
  let activeArchLayerIndex = 0;
  let activeCodeTabIndex = 0;
  let activeWitnessIndex = 0;
  let activePlateIndex = 0;
  let lastFocusedBeforeModal = null;

  const els = {
    navToggle: document.getElementById('nav-toggle'),
    primaryNav: document.getElementById('primary-nav'),
    spectrumRows: document.getElementById('spectrum-rows'),
    filterBtns: Array.from(document.querySelectorAll('.segmented-btn[data-filter]')),
    dossierCat: document.getElementById('dossier-cat'),
    dossierTitle: document.getElementById('dossier-title'),
    dossierSummary: document.getElementById('dossier-summary'),
    dossierDl: document.getElementById('dossier-dl'),
    dossierGap: document.getElementById('dossier-gap'),
    archPipeline: document.getElementById('arch-pipeline'),
    archDetailLayer: document.getElementById('arch-detail-layer'),
    archDetailTitle: document.getElementById('arch-detail-title'),
    archDetailProse: document.getElementById('arch-detail-prose'),
    archContractList: document.getElementById('arch-contract-list'),
    codeFilename: document.getElementById('code-filename'),
    codeFormatTabs: document.getElementById('code-format-tabs'),
    codeContent: document.getElementById('code-content'),
    copyCodeBtn: document.getElementById('copy-code-btn'),
    pocWitnessTabs: document.getElementById('poc-witness-tabs'),
    pocPipelineMethod: document.getElementById('poc-pipeline-method'),
    pocPlateLabel: document.getElementById('poc-plate-label'),
    pocPlateDims: document.getElementById('poc-plate-dims'),
    pocFolioBar: document.getElementById('poc-folio-bar'),
    pocFolioTabs: document.getElementById('poc-folio-tabs'),
    pocPlateImg: document.getElementById('poc-plate-img'),
    pocPlateCaptionText: document.getElementById('poc-plate-caption-text'),
    pocPlateSha: document.getElementById('poc-plate-sha'),
    pocPlateTrigger: document.getElementById('poc-plate-trigger'),
    pocWitnessName: document.getElementById('poc-witness-name'),
    pocWitnessSub: document.getElementById('poc-witness-sub'),
    pocStatStrip: document.getElementById('poc-stat-strip'),
    pocWitnessNotes: document.getElementById('poc-witness-notes'),
    pocMoePanel: document.getElementById('poc-moe-panel'),
    pocMoeModel: document.getElementById('poc-moe-model'),
    pocMoeSplit: document.getElementById('poc-moe-split'),
    pocMoeMetaGrid: document.getElementById('poc-moe-meta-grid'),
    pocAnomalySection: document.getElementById('poc-anomaly-section'),
    pocAnomalyList: document.getElementById('poc-anomaly-list'),
    pocSampleRef: document.getElementById('poc-sample-ref'),
    pocTokenList: document.getElementById('poc-token-list'),
    pocStudioLink: document.getElementById('poc-studio-link'),
    consensusCardEyebrow: document.getElementById('consensus-card-eyebrow'),
    gateConsensusPct: document.getElementById('gate-consensus-pct'),
    gateReviewPct: document.getElementById('gate-review-pct'),
    gateBarClean: document.getElementById('consensus-bar-clean'),
    gateBarReview: document.getElementById('consensus-bar-review'),
    gateCardNote: document.getElementById('consensus-card-note'),
    krakenImpactBlock: document.getElementById('kraken-impact-block'),
    krakenModelBadge: document.getElementById('kraken-model-badge'),
    krakenCompareTbody: document.getElementById('kraken-compare-tbody'),
    krakenThroughputDl: document.getElementById('kraken-throughput-dl'),
    economicsTbody: document.getElementById('economics-tbody'),
    economicsFootnote: document.getElementById('economics-footnote'),
    heroPlateTitle: document.getElementById('hero-plate-title'),
    heroPlateMeta: document.getElementById('hero-plate-meta'),
    heroPlateImg: document.getElementById('hero-plate-img'),
    heroPlateTrigger: document.getElementById('hero-plate-trigger'),
    heroTokenInk: document.getElementById('hero-token-ink'),
    heroTokenId: document.getElementById('hero-token-id'),
    heroTokenPoly: document.getElementById('hero-token-poly'),
    heroPlateSource: document.getElementById('hero-plate-source'),
    heroPlateCount: document.getElementById('hero-plate-count'),
    lightbox: document.getElementById('plate-lightbox'),
    lightboxTitle: document.getElementById('lightbox-title'),
    lightboxImg: document.getElementById('lightbox-img'),
    lightboxCaption: document.getElementById('lightbox-caption'),
    lightboxClose: document.getElementById('lightbox-close')
  };

  // --------------------------------------------------------------------------
  // 4. Mobile Navigation & Scroll Active State
  // --------------------------------------------------------------------------
  function closeMobileNav() {
    if (!els.primaryNav || !els.navToggle) return;
    els.primaryNav.classList.remove('is-open');
    els.navToggle.setAttribute('aria-expanded', 'false');
  }

  if (els.navToggle && els.primaryNav) {
    els.navToggle.addEventListener('click', function () {
      const open = els.primaryNav.classList.toggle('is-open');
      els.navToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });

    els.primaryNav.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', closeMobileNav);
    });
  }

  // --------------------------------------------------------------------------
  // 5. Render Landscape Matrix & Dossier
  // --------------------------------------------------------------------------
  function renderGranularityNode(state, isWordCol) {
    const cell = document.createElement('span');
    cell.className = 'spectrum-cell' + (isWordCol ? ' is-word-col' : '');
    if (state === 'none') {
      const dot = document.createElement('span');
      dot.className = 'gran-node is-empty';
      dot.title = 'Not covered';
      cell.appendChild(dot);
    } else if (state === 'partial') {
      const bar = document.createElement('span');
      bar.className = 'gran-node is-paleo-partial';
      bar.title = 'Corpus-specific / partial coverage';
      cell.appendChild(bar);
    } else {
      const bar = document.createElement('span');
      bar.className = 'gran-node is-' + state;
      cell.appendChild(bar);
    }
    return cell;
  }

  function renderLandscapeRows() {
    if (!els.spectrumRows) return;
    els.spectrumRows.innerHTML = '';

    const visibleItems = LANDSCAPE_ITEMS.filter(function (item) {
      if (activeFilter === 'all') return true;
      return item.category === activeFilter || item.category === 'bridge';
    });

    // Ensure selected item stays deterministic within visible filter
    if (!visibleItems.some(function (i) { return i.id === selectedLandscapeId; })) {
      selectedLandscapeId = visibleItems[0] ? visibleItems[0].id : 'scripture-pixels';
    }

    visibleItems.forEach(function (item) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'spectrum-row' +
        (item.id === selectedLandscapeId ? ' is-selected' : '') +
        (item.category === 'bridge' ? ' is-bridge' : '');
      btn.setAttribute('aria-pressed', item.id === selectedLandscapeId ? 'true' : 'false');

      const meta = document.createElement('span');
      meta.className = 'row-meta';
      const nameEl = document.createElement('span');
      nameEl.className = 'row-name';
      nameEl.textContent = item.name;
      const subEl = document.createElement('span');
      subEl.className = 'row-sub';
      subEl.textContent = item.sub;
      meta.appendChild(nameEl);
      meta.appendChild(subEl);
      btn.appendChild(meta);

      btn.appendChild(renderGranularityNode(item.granularity.folio, false));
      btn.appendChild(renderGranularityNode(item.granularity.verse, false));
      btn.appendChild(renderGranularityNode(item.granularity.line, false));
      btn.appendChild(renderGranularityNode(item.granularity.word, true));
      btn.appendChild(renderGranularityNode(item.granularity.char, false));

      btn.addEventListener('click', function () {
        selectedLandscapeId = item.id;
        renderLandscapeRows();
        renderDossier(item);
      });

      els.spectrumRows.appendChild(btn);
    });

    const selectedItem = visibleItems.find(function (i) { return i.id === selectedLandscapeId; }) || visibleItems[0];
    if (selectedItem) renderDossier(selectedItem);
  }

  function renderDossier(item) {
    els.dossierCat.textContent = item.categoryLabel;
    els.dossierCat.setAttribute('data-cat', item.category);
    els.dossierTitle.textContent = item.name;
    els.dossierSummary.textContent = item.summary;

    els.dossierDl.innerHTML = '';
    [
      { label: 'Corpus Scope', val: item.coverage },
      { label: 'Standards & Stack', val: item.techStack },
      { label: 'Primary Outputs', val: item.outputFormat }
    ].forEach(function (entry) {
      const wrap = document.createElement('div');
      wrap.className = 'dossier-dl-row';
      const dt = document.createElement('dt');
      dt.textContent = entry.label;
      const dd = document.createElement('dd');
      dd.textContent = entry.val;
      wrap.appendChild(dt);
      wrap.appendChild(dd);
      els.dossierDl.appendChild(wrap);
    });

    els.dossierGap.innerHTML = '';
    const strong = document.createElement('strong');
    strong.textContent = item.category === 'bridge' ? 'How This Completes the Stack' : 'Boundary / Missing Bridge';
    const text = document.createTextNode(item.gap);
    els.dossierGap.appendChild(strong);
    els.dossierGap.appendChild(text);
  }

  els.filterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activeFilter = btn.getAttribute('data-filter') || 'all';
      els.filterBtns.forEach(function (b) {
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      renderLandscapeRows();
    });
  });

  // --------------------------------------------------------------------------
  // 6. Render 5-Layer Architecture Explorer
  // --------------------------------------------------------------------------
  const ARCH_LAYERS = buildArchitectureLayers();

  function renderArchitecture() {
    if (!els.archPipeline) return;
    els.archPipeline.innerHTML = '';

    ARCH_LAYERS.forEach(function (layer, idx) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'arch-node';
      btn.setAttribute('role', 'tab');
      btn.setAttribute('aria-selected', idx === activeArchLayerIndex ? 'true' : 'false');

      const num = document.createElement('span');
      num.className = 'arch-step-num';
      num.innerHTML = '<span>' + layer.step + '</span><span aria-hidden="true">→</span>';

      const title = document.createElement('span');
      title.className = 'arch-node-title';
      title.textContent = layer.shortTitle;

      const tech = document.createElement('span');
      tech.className = 'arch-node-tech';
      tech.textContent = layer.shortTech;

      btn.appendChild(num);
      btn.appendChild(title);
      btn.appendChild(tech);

      btn.addEventListener('click', function () {
        activeArchLayerIndex = idx;
        activeCodeTabIndex = 0;
        renderArchitecture();
      });

      els.archPipeline.appendChild(btn);
    });

    renderArchitectureDetail();
  }

  function renderArchitectureDetail() {
    const layer = ARCH_LAYERS[activeArchLayerIndex] || ARCH_LAYERS[0];
    els.archDetailLayer.textContent = layer.step;
    els.archDetailTitle.textContent = layer.title;
    els.archDetailProse.textContent = layer.prose;

    els.archContractList.innerHTML = '';
    layer.contracts.forEach(function (c) {
      const li = document.createElement('li');
      const k = document.createElement('span');
      k.className = 'arch-contract-key';
      k.textContent = c.key;
      const v = document.createElement('span');
      v.textContent = c.val;
      li.appendChild(k);
      li.appendChild(v);
      els.archContractList.appendChild(li);
    });

    const tabs = layer.tabs || [];
    const tab = tabs[activeCodeTabIndex] || tabs[0];
    if (tabs.length > 1) {
      els.codeFormatTabs.hidden = false;
      els.codeFormatTabs.innerHTML = '';
      tabs.forEach(function (t, idx) {
        const tBtn = document.createElement('button');
        tBtn.type = 'button';
        tBtn.className = 'code-tab-btn';
        tBtn.setAttribute('role', 'tab');
        tBtn.setAttribute('aria-selected', idx === activeCodeTabIndex ? 'true' : 'false');
        tBtn.textContent = t.label;
        tBtn.addEventListener('click', function () {
          activeCodeTabIndex = idx;
          renderArchitectureDetail();
        });
        els.codeFormatTabs.appendChild(tBtn);
      });
    } else {
      els.codeFormatTabs.hidden = true;
      els.codeFormatTabs.innerHTML = '';
    }

    if (tab) {
      els.codeFilename.textContent = tab.filename;
      els.codeContent.textContent = tab.code;
    }
  }

  if (els.copyCodeBtn) {
    els.copyCodeBtn.addEventListener('click', function () {
      const txt = els.codeContent ? els.codeContent.textContent : '';
      if (!txt) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(function () {
          els.copyCodeBtn.textContent = 'Copied';
          setTimeout(function () { els.copyCodeBtn.textContent = 'Copy'; }, 1500);
        }).catch(function () {
          els.copyCodeBtn.textContent = 'Copy';
        });
      }
    });
  }

  // --------------------------------------------------------------------------
  // 7. Render Real Proof-of-Concept Showcase, Multi-Folio Plates & Hero Plate
  // --------------------------------------------------------------------------
  function getActivePlate(witness) {
    if (!witness) return null;
    const plates = witness.plates || [];
    if (plates.length > 0) {
      const idx = Math.min(activePlateIndex, plates.length - 1);
      return plates[idx] || plates[0];
    }
    return {
      label: witness.shortTitle,
      dimensions: witness.dimensions,
      caption: witness.caption,
      shaShort: witness.shaShort,
      imageSrc: witness.overlaySrc || witness.overlayDataUri || '',
      dataUri: witness.overlayDataUri || witness.overlaySrc || ''
    };
  }

  function resolvePlateSrc(plate, witness) {
    return (plate && (plate.dataUri || plate.imageSrc)) ||
      (witness && (witness.overlayDataUri || witness.overlaySrc)) ||
      '';
  }

  function renderHeroPlate() {
    const witnesses = DATA.witnesses || [];
    const primary = witnesses[0];
    if (!primary) return;

    const plate = getActivePlate(primary);
    const imgSrc = resolvePlateSrc(plate, primary);
    els.heroPlateTitle.textContent = primary.shortTitle;
    els.heroPlateMeta.textContent = primary.passageLabel + ' · Word-Polygon Overlay';
    els.heroPlateImg.src = imgSrc;
    els.heroPlateImg.alt = primary.shortTitle + ' forced-alignment word polygon overlay';

    const sample = (primary.sampleTokens && primary.sampleTokens[0]) || null;
    if (sample) {
      els.heroTokenInk.textContent = sample.diplomatic;
      els.heroTokenInk.className = primary.language === 'hbo' ? 'script-he' : 'script-grc';
      els.heroTokenId.textContent = sample.maculaIds.join(' · ');
      els.heroTokenPoly.textContent = sample.polygonSummary;
    }

    els.heroPlateSource.textContent = primary.institution;
    els.heroPlateCount.textContent = primary.wordCount + ' words · ' + primary.lineCount + ' lines';

    function openHeroModal() {
      openLightbox(
        primary.shortTitle + ' — ' + primary.passageLabel,
        imgSrc,
        primary.caption
      );
    }
    els.heroPlateTrigger.addEventListener('click', openHeroModal);
    els.heroPlateTrigger.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openHeroModal();
      }
    });
  }

  function renderMoeWitnessPanel(active) {
    if (!els.pocMoePanel) return;
    const moe = active.moeTelemetry;
    if (!moe) {
      els.pocMoePanel.hidden = true;
      return;
    }

    els.pocMoePanel.hidden = false;
    els.pocMoeModel.textContent = moe.geminiModel || 'Gemini Blind Reader + Judge';

    const cleanPct = Number(moe.consensusRatePct || 0);
    const reviewPct = Math.max(0, 100 - cleanPct);

    els.pocMoeSplit.innerHTML = '';
    const labels = document.createElement('div');
    labels.className = 'poc-split-labels';
    const left = document.createElement('span');
    left.className = 'poc-split-clean';
    left.textContent = cleanPct.toFixed(1) + '% moe_consensus (' + moe.consensusCount + ' words)';
    const right = document.createElement('span');
    right.className = 'poc-split-review';
    right.textContent = reviewPct.toFixed(1) + '% needs_review (' + moe.needsReviewCount + ' words)';
    labels.appendChild(left);
    labels.appendChild(right);

    const track = document.createElement('div');
    track.className = 'consensus-bar-track';
    const barClean = document.createElement('div');
    barClean.className = 'consensus-bar-clean';
    barClean.style.width = cleanPct.toFixed(2) + '%';
    const barRev = document.createElement('div');
    barRev.className = 'consensus-bar-review';
    barRev.style.width = reviewPct.toFixed(2) + '%';
    track.appendChild(barClean);
    track.appendChild(barRev);

    els.pocMoeSplit.appendChild(labels);
    els.pocMoeSplit.appendChild(track);

    els.pocMoeMetaGrid.innerHTML = '';
    [
      { val: String(moe.foliosProcessed) + (moe.versesLabel ? ' · ' + moe.versesLabel : ''), label: 'Folios · Verses' },
      { val: String(moe.stripsEvaluated) + ' strips', label: '5-Line Blind VLM Crops' },
      { val: moe.tokensLabel || 'n/a', label: 'Gemini Tokens (In / Out)' }
    ].forEach(function (kv) {
      const box = document.createElement('div');
      box.className = 'poc-moe-kv';
      const st = document.createElement('strong');
      st.textContent = kv.val;
      const sp = document.createElement('span');
      sp.textContent = kv.label;
      box.appendChild(st);
      box.appendChild(sp);
      els.pocMoeMetaGrid.appendChild(box);
    });

    const anomalies = moe.anomalies || [];
    if (anomalies.length > 0) {
      els.pocAnomalySection.hidden = false;
      els.pocAnomalyList.innerHTML = '';
      anomalies.forEach(function (an) {
        const li = document.createElement('li');
        li.className = 'poc-anomaly-item' + (an.tier === 'tier3_philological' ? ' is-philological' : '');

        const top = document.createElement('div');
        top.className = 'poc-anomaly-top';

        const leftMeta = document.createElement('span');
        const tokSpan = document.createElement('span');
        tokSpan.className = 'poc-anomaly-token ' + (active.language === 'hbo' ? 'script-he' : 'script-grc');
        tokSpan.textContent = an.diplomatic;
        const refSpan = document.createElement('span');
        refSpan.className = 'poc-anomaly-ref';
        refSpan.textContent = an.verseRef + (an.vlmBlind ? ' · VLM read: ' + an.vlmBlind : '');
        leftMeta.appendChild(tokSpan);
        leftMeta.appendChild(refSpan);

        const tag = document.createElement('span');
        tag.className = 'token-tag ' + (an.tier === 'tier3_philological' ? 'is-split' : 'is-special');
        tag.textContent = an.verdict || an.status;

        top.appendChild(leftMeta);
        top.appendChild(tag);

        const rat = document.createElement('p');
        rat.className = 'poc-anomaly-rationale';
        rat.textContent = an.rationale || 'Flagged by Consensus Gate for scholarly verification.';

        li.appendChild(top);
        li.appendChild(rat);
        els.pocAnomalyList.appendChild(li);
      });
    } else {
      els.pocAnomalySection.hidden = true;
      els.pocAnomalyList.innerHTML = '';
    }
  }

  function renderPocWitnesses() {
    const witnesses = DATA.witnesses || [];
    if (!witnesses.length || !els.pocWitnessTabs) return;

    els.pocWitnessTabs.innerHTML = '';
    witnesses.forEach(function (w, idx) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'segmented-btn';
      btn.setAttribute('role', 'tab');
      btn.setAttribute('aria-pressed', idx === activeWitnessIndex ? 'true' : 'false');
      btn.textContent = w.tabLabel;
      btn.addEventListener('click', function () {
        activeWitnessIndex = idx;
        activePlateIndex = 0;
        renderPocWitnesses();
      });
      els.pocWitnessTabs.appendChild(btn);
    });

    const active = witnesses[activeWitnessIndex] || witnesses[0];
    const plates = active.plates || [];
    if (plates.length > 1 && els.pocFolioBar && els.pocFolioTabs) {
      els.pocFolioBar.hidden = false;
      els.pocFolioTabs.innerHTML = '';
      plates.forEach(function (pl, pIdx) {
        const pBtn = document.createElement('button');
        pBtn.type = 'button';
        pBtn.className = 'folio-pill-btn';
        pBtn.setAttribute('role', 'tab');
        pBtn.setAttribute('aria-selected', pIdx === activePlateIndex ? 'true' : 'false');
        pBtn.textContent = pl.shortLabel || pl.label;
        pBtn.addEventListener('click', function () {
          activePlateIndex = pIdx;
          renderPocWitnesses();
        });
        els.pocFolioTabs.appendChild(pBtn);
      });
    } else if (els.pocFolioBar) {
      els.pocFolioBar.hidden = true;
      if (els.pocFolioTabs) els.pocFolioTabs.innerHTML = '';
    }

    const BASE_STUDIO_URL = els.pocStudioLink ? (els.pocStudioLink.dataset.baseHref || (els.pocStudioLink.dataset.baseHref = els.pocStudioLink.getAttribute('href') || '')) : '';
    if (els.pocStudioLink && BASE_STUDIO_URL) {
      const sep = BASE_STUDIO_URL.includes('?') ? '&' : '?';
      els.pocStudioLink.setAttribute('href', BASE_STUDIO_URL + sep + 'witness=' + encodeURIComponent(active.witnessId || ''));
    }

    const plate = getActivePlate(active);
    const imgSrc = resolvePlateSrc(plate, active);
    els.pocPipelineMethod.textContent = 'Method: ' + active.method + ' · Schema v' + (active.schemaVersion || '1.1.0');
    els.pocPlateLabel.textContent = (plate && plate.label) || (active.shortTitle + ' (' + active.passageLabel + ')');
    els.pocPlateDims.textContent = (plate && plate.dimensions) || active.dimensions;
    els.pocPlateImg.src = imgSrc;
    els.pocPlateImg.alt = ((plate && plate.label) || active.shortTitle) + ' word polygon overlay';
    els.pocPlateCaptionText.textContent = (plate && plate.caption) || active.caption;
    const shaVal = (plate && plate.shaShort) || active.shaShort;
    els.pocPlateSha.textContent = shaVal ? ('sha256:' + shaVal) : '';

    els.pocWitnessName.textContent = active.name;
    els.pocWitnessSub.textContent = active.shelfmark + ' · ' + active.dateRange + ' · ' + active.institution;
    els.pocWitnessNotes.textContent = active.notes;

    els.pocStatStrip.innerHTML = '';
    [
      { val: String(active.wordCount), label: 'Aligned Words' },
      { val: String(active.meanConfidence), label: 'Mean Confidence' },
      { val: String(active.specialCount), label: active.specialLabel }
    ].forEach(function (st) {
      const box = document.createElement('div');
      const v = document.createElement('span');
      v.className = 'poc-stat-val';
      v.textContent = st.val;
      const l = document.createElement('span');
      l.className = 'poc-stat-label';
      l.textContent = st.label;
      box.appendChild(v);
      box.appendChild(l);
      els.pocStatStrip.appendChild(box);
    });

    renderMoeWitnessPanel(active);

    els.pocSampleRef.textContent = active.sampleRef;
    els.pocTokenList.innerHTML = '';
    (active.sampleTokens || []).forEach(function (tok) {
      const li = document.createElement('li');
      li.className = 'token-row';

      const ink = document.createElement('span');
      ink.className = 'token-ink ' + (active.language === 'hbo' ? 'script-he' : 'script-grc');
      ink.textContent = tok.diplomatic;

      const gloss = document.createElement('span');
      gloss.className = 'token-gloss';
      gloss.textContent = tok.gloss + ' (' + tok.lemma + ')';
      const sub = document.createElement('span');
      sub.className = 'token-meta-sub';
      sub.textContent = tok.maculaIds.join(' · ') + ' · bbox ' + tok.bboxLabel + (tok.status ? ' · ' + tok.status : '');
      gloss.appendChild(sub);

      const tag = document.createElement('span');
      tag.className = 'token-tag' +
        (tok.relation !== 'exact' ? ' is-special' : '') +
        (tok.regionCount > 1 ? ' is-split' : '');
      tag.textContent = tok.regionCount > 1 ? 'split (' + tok.regionCount + ')' : tok.relation;

      li.appendChild(ink);
      li.appendChild(gloss);
      li.appendChild(tag);
      els.pocTokenList.appendChild(li);
    });
  }

  if (els.pocPlateTrigger) {
    const openActivePoc = function () {
      const witnesses = DATA.witnesses || [];
      const active = witnesses[activeWitnessIndex] || witnesses[0];
      if (!active) return;
      const plate = getActivePlate(active);
      openLightbox(
        ((plate && plate.label) || active.shortTitle) + ' — ' + active.passageLabel,
        resolvePlateSrc(plate, active),
        (plate && plate.caption) || active.caption
      );
    };
    els.pocPlateTrigger.addEventListener('click', openActivePoc);
    els.pocPlateTrigger.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openActivePoc();
      }
    });
  }

  // --------------------------------------------------------------------------
  // 8. Render Kraken CTC Upgrade Impact, Consensus Gate & Full-Bible Economics
  // --------------------------------------------------------------------------
  function renderKrakenImpact() {
    const impact = DATA.krakenImpact;
    if (!els.krakenImpactBlock) return;
    if (!impact || !Array.isArray(impact.compareRows) || !impact.compareRows.length) {
      els.krakenImpactBlock.hidden = true;
      return;
    }

    els.krakenImpactBlock.hidden = false;
    if (els.krakenModelBadge) {
      els.krakenModelBadge.textContent = impact.modelBadge || 'kraken_ctc_wfst_v1';
    }

    if (els.krakenCompareTbody) {
      els.krakenCompareTbody.innerHTML = '';
      impact.compareRows.forEach(function (r) {
        const tr = document.createElement('tr');
        const tdMetric = document.createElement('td');
        tdMetric.textContent = r.metric;
        const tdBefore = document.createElement('td');
        tdBefore.className = 'mono';
        tdBefore.textContent = r.before;
        const tdAfter = document.createElement('td');
        tdAfter.className = 'mono';
        tdAfter.textContent = r.after;
        const tdDelta = document.createElement('td');
        tdDelta.className = 'mono' + (r.positive ? ' kraken-delta-good' : '');
        tdDelta.textContent = r.delta;
        tr.appendChild(tdMetric);
        tr.appendChild(tdBefore);
        tr.appendChild(tdAfter);
        tr.appendChild(tdDelta);
        els.krakenCompareTbody.appendChild(tr);
      });
    }

    if (els.krakenThroughputDl && Array.isArray(impact.throughputItems)) {
      els.krakenThroughputDl.innerHTML = '';
      impact.throughputItems.forEach(function (item) {
        const wrap = document.createElement('div');
        const dt = document.createElement('dt');
        dt.textContent = item.label;
        const dd = document.createElement('dd');
        dd.textContent = item.value;
        wrap.appendChild(dt);
        wrap.appendChild(dd);
        els.krakenThroughputDl.appendChild(wrap);
      });
    }
  }

  function renderConsensusAndEconomics() {
    const econ = DATA.pilotEconomics;
    if (!econ) return;

    if (econ.gate && els.gateConsensusPct && els.gateReviewPct) {
      if (els.consensusCardEyebrow && econ.gate.eyebrow) {
        els.consensusCardEyebrow.textContent = econ.gate.eyebrow;
      }
      const cleanPct = Number(econ.gate.consensusPct || 0);
      const revPct = Number(econ.gate.needsReviewPct || 0);
      els.gateConsensusPct.textContent = cleanPct.toFixed(1) + '%';
      els.gateReviewPct.textContent = revPct.toFixed(1) + '%';
      if (els.gateBarClean) els.gateBarClean.style.width = cleanPct.toFixed(2) + '%';
      if (els.gateBarReview) els.gateBarReview.style.width = revPct.toFixed(2) + '%';
      if (els.gateCardNote) els.gateCardNote.textContent = econ.gate.note || '';
    }

    if (econ.rows && econ.rows.length && els.economicsTbody) {
      els.economicsTbody.innerHTML = '';
      econ.rows.forEach(function (row) {
        const tr = document.createElement('tr');
        if (row.rowType === 'measured') tr.className = 'is-measured';
        if (row.rowType === 'full_bible') tr.className = 'is-full-bible';

        [
          row.scope,
          row.folios,
          row.strips,
          row.words,
          row.tokens,
          row.batchCost,
          row.latencyCompute,
          row.exceptionQueue
        ].forEach(function (cellVal, idx) {
          const td = document.createElement('td');
          if (idx > 0) td.className = 'mono';
          td.textContent = cellVal;
          tr.appendChild(td);
        });

        els.economicsTbody.appendChild(tr);
      });
    }

    if (els.economicsFootnote && econ.footnote) {
      els.economicsFootnote.textContent = econ.footnote;
    }
  }

  // --------------------------------------------------------------------------
  // 9. Viewport-Anchored Lightbox + Layered Escape Key Handling (UX P5 & P9)
  // --------------------------------------------------------------------------
  function openLightbox(title, imgSrc, caption) {
    if (!els.lightbox) return;
    lastFocusedBeforeModal = document.activeElement;
    els.lightboxTitle.textContent = title;
    els.lightboxImg.src = imgSrc || '';
    els.lightboxImg.alt = title;
    els.lightboxCaption.textContent = caption || '';
    els.lightbox.hidden = false;
    document.body.style.overflow = 'hidden';
    if (els.lightboxClose) els.lightboxClose.focus();
  }

  function closeLightbox() {
    if (!els.lightbox || els.lightbox.hidden) return;
    els.lightbox.hidden = true;
    document.body.style.overflow = '';
    if (lastFocusedBeforeModal && typeof lastFocusedBeforeModal.focus === 'function') {
      lastFocusedBeforeModal.focus();
    }
  }

  if (els.lightboxClose) {
    els.lightboxClose.addEventListener('click', closeLightbox);
  }
  if (els.lightbox) {
    els.lightbox.addEventListener('click', function (e) {
      if (e.target === els.lightbox) closeLightbox();
    });
  }

  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    // Innermost-to-outermost dismissal: lightbox modal first, then mobile nav drawer
    if (els.lightbox && !els.lightbox.hidden) {
      closeLightbox();
      return;
    }
    if (els.primaryNav && els.primaryNav.classList.contains('is-open')) {
      closeMobileNav();
      if (els.navToggle) els.navToggle.focus();
    }
  });

  // --------------------------------------------------------------------------
  // 10. Initialize
  // --------------------------------------------------------------------------
  renderLandscapeRows();
  renderArchitecture();
  renderHeroPlate();
  renderPocWitnesses();
  renderKrakenImpact();
  renderConsensusAndEconomics();
})();
