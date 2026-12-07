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
  "minor_font": "Calibri"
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
   "time_marker": 2.0,
   "look": "neue-emerald",
   "notes_auto": false,
   "time_suggested": 1.0,
   "time_source": "marker"
  },
  {
   "index": 1,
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
   "notes": "Key ideas.\nCover 3 points: Time-to-event, Censoring and Hazard.\nTransition → Reading a Kaplan–Meier curve.",
   "time_min": 1.75,
   "section": "Concepts",
   "layout": "bullets",
   "source_notes": "",
   "time_marker": null,
   "look": "neue-emerald",
   "notes_auto": true,
   "time_suggested": 1.75,
   "time_source": "suggested"
  },
  {
   "index": 2,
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
   "time_marker": 4.0,
   "look": "neue-emerald",
   "notes_auto": false,
   "time_suggested": 2.0,
   "time_source": "marker"
  },
  {
   "index": 3,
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
   "notes": "Cox model output.\nThe table has 3 rows across 4 columns (Term, HR, 95% CI, p); call out the row that matters most.\nMention: Illustrative model on simulated data.\nTransition → Checking assumptions.",
   "time_min": 2.25,
   "section": "Modelling",
   "layout": "table",
   "source_notes": "",
   "time_marker": null,
   "look": "neue-emerald",
   "notes_auto": true,
   "time_suggested": 2.25,
   "time_source": "suggested"
  },
  {
   "index": 4,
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
   "notes": "Checking assumptions.\nCover 3 points: Proportional hazards, Functional form and Influence.\nTransition → Your turn.",
   "time_min": 1.75,
   "section": "Modelling",
   "layout": "bullets",
   "source_notes": "",
   "time_marker": null,
   "look": "neue-emerald",
   "notes_auto": true,
   "time_suggested": 1.75,
   "time_source": "suggested"
  },
  {
   "index": 5,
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
   "time_marker": 15.0,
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
 "theme": "neue-emerald",
 "max_minutes": null,
 "duration_min": 26.75,
 "library": {
  "source_filename": "survival-analysis-workshop.pptx",
  "added_at": "2026-12-04T16:48:59+00:00",
  "last_opened_at": null
 }
});
