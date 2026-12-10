(window.DECKFORGE_DECKS = window.DECKFORGE_DECKS || []).push({
 "schema": 2,
 "id": "clinical-data-standards-101",
 "title": "Clinical Data Standards 101",
 "source_title": "Clinical Data Standards 101",
 "subtitle": "Onboarding · Statistical Programming · Ana Lima",
 "author": "Ana Lima",
 "aspect": 1.3333,
 "source_theme": {
  "name": "Neue Clinical",
  "colors": {
   "dk1": "#000000",
   "lt1": "#FFFFFF",
   "dk2": "#0F1720",
   "lt2": "#EEECE1",
   "accent1": "#0E8F83",
   "accent2": "#3A62C9",
   "accent3": "#7650B6",
   "accent4": "#8064A2",
   "accent5": "#4BACC6",
   "accent6": "#F79646",
   "hlink": "#0000FF",
   "folHlink": "#800080"
  },
  "major_font": "Source Sans Pro",
  "minor_font": "Source Sans Pro",
  "background": "#FFFFFF",
  "dark": false,
  "title_color": "#000000",
  "body_color": "#000000",
  "title_font": "Source Sans Pro",
  "body_font": "Source Sans Pro",
  "logo": null
 },
 "source": {
  "filename": "clinical-data-standards-101.pptx",
  "slides_total": 9,
  "hidden_skipped": 0
 },
 "sections": [
  {
   "name": "Why standards",
   "slides": [
    0,
    1,
    2
   ],
   "budget_min": 6.0
  },
  {
   "name": "SDTM",
   "slides": [
    3,
    4
   ],
   "budget_min": 3.5
  },
  {
   "name": "ADaM",
   "slides": [
    5,
    6
   ],
   "budget_min": 3.5
  },
  {
   "name": "Wrap-up",
   "slides": [
    7,
    8
   ],
   "budget_min": 3.0
  }
 ],
 "slides": [
  {
   "index": 0,
   "source_index": 1,
   "title": "Clinical Data Standards 101",
   "subtitle": "Onboarding · Statistical Programming · Ana Lima",
   "lede": "",
   "bullets": [],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Ask who has worked with SDTM before — adapt depth accordingly.",
   "time_min": 1.0,
   "section": "Why standards",
   "layout": "title",
   "source_notes": "Ask who has worked with SDTM before — adapt depth accordingly.",
   "original_notes": "Ask who has worked with SDTM before — adapt depth accordingly.",
   "time_marker": 1.0,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 1.0,
   "time_source": "marker"
  },
  {
   "index": 1,
   "source_index": 2,
   "title": "Why standards matter",
   "subtitle": "",
   "lede": "",
   "bullets": [
    {
     "text": "Regulators: Submissions must follow CDISC standards",
     "level": 0
    },
    {
     "text": "Reuse: The same program works across studies",
     "level": 0
    },
    {
     "text": "Traceability: Every number links back to collected data",
     "level": 0
    }
   ],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Anchor on traceability — it is what reviewers check first.",
   "time_min": 3.0,
   "section": "Why standards",
   "layout": "bullets",
   "source_notes": "Anchor on traceability — it is what reviewers check first.",
   "original_notes": "Anchor on traceability — it is what reviewers check first.",
   "time_marker": 3.0,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 1.75,
   "time_source": "marker"
  },
  {
   "index": 2,
   "source_index": 3,
   "title": "The data journey",
   "subtitle": "",
   "lede": "",
   "bullets": [
    {
     "text": "From collection to the tables in the CSR",
     "level": 0
    }
   ],
   "captions": [],
   "tables": [],
   "images": [
    {
     "src": "images/slide03-image01.png",
     "alt": "CRF to SDTM to ADaM to TLG",
     "width": 1400,
     "height": 420,
     "supported": true
    }
   ],
   "notes": "Walk left to right; we will zoom into SDTM and ADaM.",
   "time_min": 2.0,
   "section": "Why standards",
   "layout": "split",
   "source_notes": "Walk left to right; we will zoom into SDTM and ADaM.",
   "original_notes": "Walk left to right; we will zoom into SDTM and ADaM.",
   "time_marker": 2.0,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 1.5,
   "time_source": "marker"
  },
  {
   "index": 3,
   "source_index": 4,
   "title": "SDTM",
   "subtitle": "Study Data Tabulation Model",
   "lede": "",
   "bullets": [],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Section 2: the tabulation layer.",
   "time_min": 0.5,
   "section": "SDTM",
   "layout": "section",
   "source_notes": "Section 2: the tabulation layer.",
   "original_notes": "Section 2: the tabulation layer.",
   "time_marker": 0.5,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 0.75,
   "time_source": "marker"
  },
  {
   "index": 4,
   "source_index": 5,
   "title": "Core SDTM domains",
   "subtitle": "",
   "lede": "",
   "bullets": [],
   "captions": [],
   "tables": [
    {
     "header": true,
     "rows": [
      [
       {
        "text": "Domain",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Name",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "One record per",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "DM",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Demographics",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Subject",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "AE",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Adverse Events",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Event",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "EX",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Exposure",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Dosing interval",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "LB",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Laboratory",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Test per visit",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "VS",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Vital Signs",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "Measurement",
        "colspan": 1,
        "rowspan": 1
       }
      ]
     ]
    }
   ],
   "images": [],
   "notes": "Emphasise the 'one record per' column — it drives every merge.",
   "time_min": 3.0,
   "section": "SDTM",
   "layout": "table",
   "source_notes": "Emphasise the 'one record per' column — it drives every merge.",
   "original_notes": "Emphasise the 'one record per' column — it drives every merge.",
   "time_marker": 3.0,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 2.25,
   "time_source": "marker"
  },
  {
   "index": 5,
   "source_index": 6,
   "title": "ADaM",
   "subtitle": "Analysis Data Model",
   "lede": "",
   "bullets": [],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Section 3: analysis-ready data.",
   "time_min": 0.5,
   "section": "ADaM",
   "layout": "section",
   "source_notes": "Section 3: analysis-ready data.",
   "original_notes": "Section 3: analysis-ready data.",
   "time_marker": 0.5,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 0.75,
   "time_source": "marker"
  },
  {
   "index": 6,
   "source_index": 7,
   "title": "ADaM principles",
   "subtitle": "",
   "lede": "",
   "bullets": [
    {
     "text": "Analysis-ready: One proc away from the table",
     "level": 0
    },
    {
     "text": "Traceable: Keep source variables and derivation flags",
     "level": 0
    },
    {
     "text": "ADSL: one record per subject",
     "level": 1
    },
    {
     "text": "BDS: one record per parameter per timepoint",
     "level": 1
    },
    {
     "text": "Documented: Define-XML describes every variable",
     "level": 0
    }
   ],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Show a real ADSL if time allows.",
   "time_min": 3.0,
   "section": "ADaM",
   "layout": "bullets",
   "source_notes": "Show a real ADSL if time allows.",
   "original_notes": "Show a real ADSL if time allows.",
   "time_marker": 3.0,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 2.0,
   "time_source": "marker"
  },
  {
   "index": 7,
   "source_index": 8,
   "title": "Quick check",
   "subtitle": "Which dataset would you use to count subjects with a serious AE?",
   "lede": "",
   "bullets": [],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Answer: ADAE with ADSL flags — take two guesses from the room first.",
   "time_min": 2.0,
   "section": "Wrap-up",
   "layout": "statement",
   "source_notes": "Answer: ADAE with ADSL flags — take two guesses from the room first.",
   "original_notes": "Answer: ADAE with ADSL flags — take two guesses from the room first.",
   "time_marker": 2.0,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 1.0,
   "time_source": "marker"
  },
  {
   "index": 8,
   "source_index": 9,
   "title": "Key takeaways",
   "subtitle": "",
   "lede": "",
   "bullets": [
    {
     "text": "SDTM tabulates what was collected",
     "level": 0
    },
    {
     "text": "ADaM makes analysis reproducible",
     "level": 0
    },
    {
     "text": "Traceability connects the two",
     "level": 0
    }
   ],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Point to the internal wiki for next steps.",
   "time_min": 1.0,
   "section": "Wrap-up",
   "layout": "bullets",
   "source_notes": "Point to the internal wiki for next steps.",
   "original_notes": "Point to the internal wiki for next steps.",
   "time_marker": 1.0,
   "background": null,
   "look": "neue-bridge",
   "notes_auto": false,
   "time_suggested": 1.75,
   "time_source": "marker"
  }
 ],
 "settings": {
  "theme": "neue-bridge",
  "notes": "missing"
 },
 "theme_css": "theme.css",
 "theme": "neue-bridge",
 "max_minutes": null,
 "duration_min": 16.0,
 "library": {
  "source_filename": "clinical-data-standards-101.pptx",
  "added_at": "2026-12-04T22:44:49+00:00",
  "last_opened_at": null
 }
});
