(window.DECKFORGE_DECKS = window.DECKFORGE_DECKS || []).push({
 "schema": 2,
 "id": "survival-analysis-workshop",
 "title": "Survival Analysis Workshop",
 "source_title": "Survival Analysis Workshop",
 "subtitle": "Hands-on workshop · Kaplan–Meier to Cox",
 "author": "Ana Lima",
 "aspect": 1.7777,
 "source_theme": {
  "name": "Office Theme",
  "colors": {
   "dk1": "#000000",
   "lt1": "#FFFFFF",
   "dk2": "#1F497D",
   "lt2": "#EEECE1",
   "accent1": "#10B981",
   "accent2": "#0EA5E9",
   "accent3": "#9BBB59",
   "accent4": "#8064A2",
   "accent5": "#4BACC6",
   "accent6": "#F79646",
   "hlink": "#0000FF",
   "folHlink": "#800080"
  },
  "major_font": "Calibri",
  "minor_font": "Calibri",
  "background": "#FFFFFF",
  "dark": false,
  "title_color": "#000000",
  "body_color": "#000000",
  "title_font": "Calibri",
  "body_font": "Calibri",
  "logo": null
 },
 "source": {
  "filename": "survival-analysis-workshop.pptx",
  "slides_total": 6,
  "hidden_skipped": 0
 },
 "sections": [
  {
   "name": "Concepts",
   "slides": [
    0,
    1,
    2
   ],
   "budget_min": 7.75
  },
  {
   "name": "Modelling",
   "slides": [
    3,
    4
   ],
   "budget_min": 4.0
  },
  {
   "name": "Practice",
   "slides": [
    5
   ],
   "budget_min": 15.0
  }
 ],
 "slides": [
  {
   "index": 0,
   "source_index": 1,
   "title": "Survival Analysis in Practice",
   "subtitle": "Hands-on workshop · Kaplan–Meier to Cox",
   "lede": "",
   "bullets": [],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Check everyone has the notebook open.",
   "time_min": 2.0,
   "section": "Concepts",
   "layout": "title",
   "source_notes": "Check everyone has the notebook open.",
   "original_notes": "Check everyone has the notebook open.",
   "time_marker": 2.0,
   "background": null,
   "look": "neue-emerald",
   "notes_auto": false,
   "time_suggested": 1.0,
   "time_source": "marker"
  },
  {
   "index": 1,
   "source_index": 2,
   "title": "Key ideas",
   "subtitle": "",
   "lede": "",
   "bullets": [
    {
     "text": "Time-to-event: Not just whether, but when",
     "level": 0
    },
    {
     "text": "Censoring: Incomplete follow-up is information",
     "level": 0
    },
    {
     "text": "Hazard: The instantaneous risk at time t",
     "level": 0
    }
   ],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "• Key ideas — 3 points to cover:\n  – Time-to-event — Not just whether, but when\n  – Censoring — Incomplete follow-up is information\n  – Hazard — The instantaneous risk at time t\n• Tip: Repeat the one thing you want them to remember.\n• Up next: “Reading a Kaplan–Meier curve” — Steps are events.",
   "time_min": 1.75,
   "section": "Concepts",
   "layout": "bullets",
   "source_notes": "",
   "original_notes": "",
   "time_marker": null,
   "background": null,
   "look": "neue-emerald",
   "notes_auto": true,
   "time_suggested": 1.75,
   "time_source": "suggested"
  },
  {
   "index": 2,
   "source_index": 3,
   "title": "Reading a Kaplan–Meier curve",
   "subtitle": "",
   "lede": "",
   "bullets": [
    {
     "text": "Steps are events",
     "level": 0
    },
    {
     "text": "Ticks are censored subjects",
     "level": 0
    },
    {
     "text": "Compare medians, not endpoints",
     "level": 0
    }
   ],
   "captions": [],
   "tables": [],
   "images": [
    {
     "src": "images/slide03-image01.png",
     "alt": "Kaplan–Meier curves for treatment and control",
     "width": 1200,
     "height": 700,
     "supported": true
    }
   ],
   "notes": "Ask: where is the median for each arm? Give them 30 seconds.",
   "time_min": 4.0,
   "section": "Concepts",
   "layout": "split",
   "source_notes": "Ask: where is the median for each arm? Give them 30 seconds.",
   "original_notes": "Ask: where is the median for each arm? Give them 30 seconds.",
   "time_marker": 4.0,
   "background": null,
   "look": "neue-emerald",
   "notes_auto": false,
   "time_suggested": 2.0,
   "time_source": "marker"
  },
  {
   "index": 3,
   "source_index": 4,
   "title": "Cox model output",
   "subtitle": "",
   "lede": "",
   "bullets": [],
   "captions": [
    "Illustrative model on simulated data."
   ],
   "tables": [
    {
     "header": true,
     "rows": [
      [
       {
        "text": "Term",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "HR",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "95% CI",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "p",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "Treatment",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "0.62",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "0.48–0.80",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "<0.001",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "Age (10y)",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "1.18",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "1.05–1.33",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "0.006",
        "colspan": 1,
        "rowspan": 1
       }
      ],
      [
       {
        "text": "ECOG 1 vs 0",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "1.41",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "1.09–1.82",
        "colspan": 1,
        "rowspan": 1
       },
       {
        "text": "0.009",
        "colspan": 1,
        "rowspan": 1
       }
      ]
     ]
    }
   ],
   "images": [],
   "notes": "• Talk through the table: HR, 95% CI and p by Term (3 rows).\n  – Treatment — HR 0.62, 95% CI 0.48–0.80, p <0.001\n  – Age (10y) — HR 1.18, 95% CI 1.05–1.33, p 0.006\n  – ECOG 1 vs 0 — HR 1.41, 95% CI 1.09–1.82, p 0.009\n• Source: Illustrative model on simulated data.\n• Picks up from “Reading a Kaplan–Meier curve” — Steps are events (same thread: the evidence).\n• Tip: Say where the numbers come from and how reliable they are.\n• Then: “Checking assumptions” — Proportional hazards — Schoenfeld residuals.",
   "time_min": 2.25,
   "section": "Modelling",
   "layout": "table",
   "source_notes": "",
   "original_notes": "",
   "time_marker": null,
   "background": null,
   "look": "neue-emerald",
   "notes_auto": true,
   "time_suggested": 2.25,
   "time_source": "suggested"
  },
  {
   "index": 4,
   "source_index": 5,
   "title": "Checking assumptions",
   "subtitle": "",
   "lede": "",
   "bullets": [
    {
     "text": "Proportional hazards: Schoenfeld residuals",
     "level": 0
    },
    {
     "text": "Functional form: Martingale residuals",
     "level": 0
    },
    {
     "text": "Influence: dfbeta plots",
     "level": 0
    }
   ],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "• Checking assumptions — 3 points to make:\n  – Proportional hazards — Schoenfeld residuals\n  – Functional form — Martingale residuals\n  – Influence — dfbeta plots\n• Link back to “Cox model output” — Illustrative model on simulated data.\n• Next: “Your turn” — Exercise 3 in the notebook — 15 minutes.",
   "time_min": 1.75,
   "section": "Modelling",
   "layout": "bullets",
   "source_notes": "",
   "original_notes": "",
   "time_marker": null,
   "background": null,
   "look": "neue-emerald",
   "notes_auto": true,
   "time_suggested": 1.75,
   "time_source": "suggested"
  },
  {
   "index": 5,
   "source_index": 6,
   "title": "Your turn",
   "subtitle": "Exercise 3 in the notebook — 15 minutes",
   "lede": "",
   "bullets": [],
   "captions": [],
   "tables": [],
   "images": [],
   "notes": "Walk around the room.",
   "time_min": 15.0,
   "section": "Practice",
   "layout": "statement",
   "source_notes": "Walk around the room.",
   "original_notes": "Walk around the room.",
   "time_marker": 15.0,
   "background": null,
   "look": "neue-emerald",
   "notes_auto": false,
   "time_suggested": 1.0,
   "time_source": "marker"
  }
 ],
 "settings": {
  "theme": "neue-emerald",
  "notes": "missing"
 },
 "theme_css": "theme.css",
 "theme": "neue-emerald",
 "max_minutes": null,
 "duration_min": 26.75,
 "library": {
  "source_filename": "survival-analysis-workshop.pptx",
  "added_at": "2026-12-04T22:44:51+00:00",
  "last_opened_at": null
 }
});
