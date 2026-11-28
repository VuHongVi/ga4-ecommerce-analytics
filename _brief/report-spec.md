# Report Spec - GA4 Merchandise Store analytics (Power BI)

## Report identity
- Report name: GA4Shop (powerbi/GA4Shop.pbip)
- Semantic model: GA4Shop.SemanticModel (local, new; Import from the CSV outputs in results/ written by `python -m ga4shop`)
- Audience: hiring managers / analytics leads reviewing a DA portfolio; in the story, the store's head of e-commerce, performance-marketing lead, CRM lead and finance
- Primary purpose: one report where the analyst (DA) brings together the outputs of every role - DE (data quality), DS (models), BA (recommendations) - and turns them into decisions
- Delivery target: local PBIP committed to the repo, page screenshots + PDF in the README (no Fabric publish)

## Semantic model binding
- Entry mode: Local Model (created in this build)
- Model name: GA4Shop
- connectionString: byPath ../GA4Shop.SemanticModel
- Data source: M parameter `CsvFolder` = `D:\Vi\DA_Game\ga4-ecommerce-analytics\powerbi\data\` (copied from results/tables + results/data_quality.csv + a KPI table generated from results/metrics.json)

## User decisions and constraints
- Scope: the five analysis levels already computed; no new analysis in Power BI
- Page count: 10
- Interactivity: page navigator on every page; slicers only where they answer a question: attribution view (as tracked / internal removed), forecast metric (orders / sessions), funnel segment (All / device / user type)
- Design direction: same editorial identity as the other three portfolio reports; every page kicker names the level and the role whose output it shows (e.g. "LEVEL 3 - PREDICTIVE - DS")
- Publishing: none
- Tooling: Python export -> TMDL generator -> Node PBIR generator (shared pbir_lib.js) -> powerbi-report-author validate -> Power BI Desktop preview, screenshots and DAX reconciliation
- Model edit permissions: new model; numbers come from measures/columns; no hard-coded numbers in DAX
- Accessibility: WCAG AA contrast, alt text on every chart, highlighted series also named in text
- Data caveats shown in the report: revenue stops 2021-01-26; self-referral; 26% unassigned sessions; half of purchase sessions miss cart/checkout events; obfuscated sample; no marketing cost (no ROAS)

## Narrative
- Core story: the holiday peak doubled revenue per day, and more of that came from better conversion than from more traffic. Behind it sit three tracking flaws the team must fix before trusting channel numbers. Once fixed, Organic Search and Referral carry the store. The money left on the table is in abandoned carts and one-time buyers, and a propensity model lets CRM reach 89% of next-fortnight buyers by contacting 20% of active users.
- Audience promise: every page opens with a one-line takeaway; every chart has its definition as subtitle and an insight with a source line.
- Key questions: What happened? Why? What will happen? Who and what drives it? What should we do, and what is it worth?

## Design identity
- Tone: Editorial analyst briefing (shared with Flood-It, Cookie Cats, Google Play)
- Signature: takeaway headline + kicker naming level and role + definition subtitles + accent-barred insight card ending in a grey Source line

## Page plan
1. Overview - Executive Summary. Six KPI cards; weekly revenue and conversion; ranked recommendation panel (BA).
2. Holiday season (L1-L2, DA) - Narrative. Daily orders/sessions line; KPI-tree driver bars (traffic / conversion / AOV share of the peak lift); period table.
3. Channels (L2, DA + DE) - Analytical. Channel table with conversion CI; revenue share bars with Internal referral and Unassigned highlighted.
4. Attribution (L4, DS) - Comparative. Conversion share by channel x model (clustered bars); view slicer; Markov vs last click insight.
5. Funnel (L2, DA) - Analytical. Funnel bars for All; step conversion new vs returning; tracking-gap cards.
6. Products & basket (L1 + L4, DA + DS) - Analytical. Category revenue bars; Pareto curve; cross-sell rules table.
7. Customers (L4, DS) - Comparative. RFM segments (buyers vs revenue share); behaviour clusters table; weekly cohort retention matrix.
8. Purchase propensity (L3, DS) - Analytical. Gains curve model vs rule; model comparison table; feature importance bars.
9. Forecast (L3, DS) - Analytical. History + 14-day forecast with 80% band; metric slicer; backtest table.
10. Data quality & limitations (DE) - Narrative. 15 data tests table; limitations text.

## Design system summary
- Theme: PortfolioEditorial (shared) - background #FCFCFB, text #0B0B0B, secondary #52514E, dataColors [#2A78D6, #EB6834, #1BAF7A]
- Colour semantics: blue = primary metric / the store as it is; orange = the series the page argues about (highlighted channel, the model vs the rule, forecast); aqua only for a third series (Markov in attribution); grey #9A9893 for the rule baseline / random line
- Typography / layout: as the other reports (Segoe UI, 1920 x 1080, 12 x 12 grid, margin 32, gutter 24)

## Model requirements
- Tables (CSV in powerbi/data, from results/): kpi (metric, value, label, format), weekly_kpis, daily_kpis, periods, kpi_tree, categories, products, channels, funnel (all three funnel tables stacked with a `dimension` column), cohort_retention, attribution, propensity_model_comparison, propensity_deciles_test, propensity_importance, propensity_latest_deciles, forecast_history, forecast, forecast_scores, rfm_segments, behaviour_clusters, basket_rules (non-variant rules only), recommendations, data_quality
- Measures: KPI lookups (Revenue, Orders, Buyers, Sessions, Conversion Rate, AOV); Weekly Conversion = DIVIDE(SUM purchases, SUM sessions); Conversion Share; Cumulative Share of Buyers; Forecast / Low / High; Actual; Retention
- Relationships: none (each visual reads one table)
- Reconciliation: DAX query generated from results/metrics.json, every row PASS

## Canonical design contract

```yaml
Design Brief:
  generated_by: powerbi-report-cli
  contract_version: 1
  mode: greenfield
  design_identity:
    tone: "Editorial analyst briefing: warm off-white canvas, near-black type, blue for the store, orange for the series the page argues about"
    signature: "Kicker naming the analysis level and the role, takeaway headline, definition subtitles, accent-barred insight card ending in a grey Source line"
  archetype: Narrative Story
  navigation_model: page_navigator
  color_map:
    - { measure: "_Measures[Revenue]", color: "#2A78D6", tint: "#CDE2FB" }
    - { measure: "_Measures[Weekly Conversion]", color: "#EB6834", tint: "#FBE1D6" }
    - { measure: "channels[revenue_share]", color: "#2A78D6", highlight: "#EB6834 for Internal referral and Unassigned" }
    - { measure: "_Measures[Conversion Share]", color: "by model: Last click #2A78D6, Markov #1BAF7A, others theme" }
    - { measure: "_Measures[Cumulative Share of Buyers]", color: "model #EB6834, rule #9A9893" }
    - { measure: "_Measures[Forecast]", color: "#EB6834", band: "#FBE1D6" }
    - { measure: "_Measures[Actual]", color: "#2A78D6" }
  pages:
    - name: Overview
      role: landing
      archetype: Executive
      layout_variant: A
      variant_rationale: "Decision first: six scalars, one trend, the ranked actions."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], kpis: [1, 2, 13, 4], trend: [1, 4, 7, 11], insight: [1, 11, 7, 13], actions: [7, 4, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "Holiday conversion doubled revenue; tracking fixes and carts are next" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: kpi_revenue, region: kpis, kind: cardVisual, slot: 1, of: 6, field_bindings: "_Measures[Revenue]", subtitle: "Distinct orders, Nov 1 - Jan 25 (revenue not recorded after).", color_strategy: none }
          - { id: kpi_orders, region: kpis, kind: cardVisual, slot: 2, of: 6, field_bindings: "_Measures[Orders]", subtitle: "Distinct transactions, Nov 1 - Jan 31.", color_strategy: none }
          - { id: kpi_buyers, region: kpis, kind: cardVisual, slot: 3, of: 6, field_bindings: "_Measures[Buyers]", subtitle: "Users with at least one order.", color_strategy: none }
          - { id: kpi_sessions, region: kpis, kind: cardVisual, slot: 4, of: 6, field_bindings: "_Measures[Sessions]", subtitle: "user_pseudo_id + ga_session_id.", color_strategy: none }
          - { id: kpi_cr, region: kpis, kind: cardVisual, slot: 5, of: 6, field_bindings: "_Measures[Conversion Rate]", subtitle: "Sessions with a purchase / sessions.", color_strategy: none }
          - { id: kpi_aov, region: kpis, kind: cardVisual, slot: 6, of: 6, field_bindings: "_Measures[AOV]", subtitle: "Revenue / orders.", color_strategy: none }
          - { id: trend, region: trend, kind: lineClusteredColumnComboChart, title: "Weekly revenue and conversion rate", subtitle: "Columns = revenue (weeks after Jan 25 not recorded); line = sessions with a purchase / sessions.", field_bindings: { Category: "weekly_kpis[week_start]", Y: "_Measures[Revenue Weekly]", Y2: "_Measures[Weekly Conversion]" }, color_strategy: measure_match }
          - { id: insight, region: insight, kind: textbox, text: "generated from metrics.json: peak week, revenue/day change, KPI-tree shares", insight_basis: "metrics.descriptive" }
          - { id: actions, region: actions, kind: tableEx, title: "What to do next, ranked", field_bindings: { Values: ["recommendations[rank]", "recommendations[action]", "recommendations[value]", "recommendations[how_to_validate]"] } }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: actions, pct_of_content: 41 }, balance_rationale: "KPI strip on top; trend + insight left, actions right." }
    - name: Holiday season
      role: detail
      archetype: Narrative
      layout_variant: B
      variant_rationale: "Time story on the left, the decomposition that explains it on the right."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], daily: [1, 2, 8, 11], tree: [8, 2, 13, 7], periods: [8, 7, 13, 11], insight: [1, 11, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "The peak doubled revenue per day, mostly through conversion" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: daily, region: daily, kind: lineChart, title: "Daily orders", subtitle: "Distinct orders per day; Thanksgiving to Dec 20 = peak.", field_bindings: { Category: "daily_kpis[date]", Y: "_Measures[Orders Daily]" } }
          - { id: tree, region: tree, kind: barChart, title: "What drove the peak's extra revenue per day", subtitle: "Log share of the change vs pre-peak: traffic x conversion x AOV.", field_bindings: { Category: "kpi_tree[driver]", Y: "kpi_tree[share_of_change]" } }
          - { id: periods, region: periods, kind: tableEx, title: "Season periods", field_bindings: { Values: ["periods[period]", "periods[sessions_per_day]", "periods[conversion_rate]", "periods[aov_usd]", "periods[revenue_per_day]"] } }
          - { id: insight, region: insight, kind: textbox, text: "generated from metrics.json", insight_basis: "metrics.descriptive + diagnostic.peak_vs_prepeak_conversion" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: daily, pct_of_content: 48 }, balance_rationale: "Trend dominates; explanation stacked right." }
    - name: Channels
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "Bars for the share argument, table for the evidence with intervals."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], bars: [1, 2, 6, 11], table: [6, 2, 13, 11], insight: [1, 11, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "A third of revenue is credited to the store's own pages" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: bars, region: bars, kind: barChart, title: "Revenue share by channel (as tracked)", subtitle: "Orange = tracking artefacts: Internal referral (self-referral) and Unassigned (no source).", field_bindings: { Category: "channels[channel]", Y: "channels[revenue_share]" }, color_strategy: semantic }
          - { id: table, region: table, kind: tableEx, title: "Channel quality", field_bindings: { Values: ["channels[channel]", "channels[sessions]", "channels[engaged_rate]", "channels[conversion_rate]", "channels[cr_low]", "channels[cr_high]", "channels[revenue_per_session]"] } }
          - { id: insight, region: insight, kind: textbox, text: "generated", insight_basis: "metrics.diagnostic" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: table, pct_of_content: 48 }, balance_rationale: "Two halves; insight across." }
    - name: Attribution
      role: detail
      archetype: Comparative
      layout_variant: A
      variant_rationale: "One comparison (model x channel) with a view toggle."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 6, 2], filters: [6, 1, 9, 2], nav: [9, 1, 13, 2], chart: [1, 2, 9, 13], insight: [9, 2, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "Fixing self-referral moves credit to Organic and Direct" }
          - { id: view_slicer, region: filters, kind: slicer, field_bindings: "attribution[view]", style: dropdown, default: "internal removed" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: chart, region: chart, kind: clusteredBarChart, title: "Share of first orders credited to each channel, by model", subtitle: "Rule-based models vs a first-order Markov chain (removal effect).", field_bindings: { Category: "attribution[channel]", Y: "_Measures[Conversion Share]", Legend: "attribution[model]" } }
          - { id: insight, region: insight, kind: textbox, text: "generated", insight_basis: "metrics.attribution" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: chart, pct_of_content: 67 }, balance_rationale: "The comparison is the page." }
    - name: Funnel
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "Funnel, its segment split, and the tracking-gap caveat side by side."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], funnel: [1, 2, 6, 11], seg: [6, 2, 10, 11], gaps: [10, 2, 13, 11], insight: [1, 11, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "Most visitors leave before the cart; returning users convert 4.6x" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: funnel, region: funnel, kind: barChart, title: "Session funnel", subtitle: "Share of all sessions reaching each step in order.", field_bindings: { Category: "funnel[step]", Y: "funnel[rate_of_sessions]" }, filters: "funnel[dimension] = All" }
          - { id: seg, region: seg, kind: clusteredColumnChart, title: "Step conversion: new vs returning", field_bindings: { Category: "funnel[step]", Y: "funnel[step_conversion]", Legend: "funnel[segment]" }, filters: "funnel[dimension] = User type" }
          - { id: gaps, region: gaps, kind: cardVisual, title: "Tracking gaps", field_bindings: ["_Measures[Purchases Without Checkout]", "_Measures[Cart Users Bought 7d]"] }
          - { id: insight, region: insight, kind: textbox, text: "generated", insight_basis: "metrics.diagnostic" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: funnel, pct_of_content: 41 }, balance_rationale: "Three columns read left to right." }
    - name: Products and basket
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "What sells and what sells together."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], cats: [1, 2, 6, 7], pareto: [1, 7, 6, 11], rules: [6, 2, 13, 11], insight: [1, 11, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "Apparel is half the revenue; real cross-sell pairs are few" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: cats, region: cats, kind: barChart, title: "Revenue share by category", field_bindings: { Category: "categories[item_category]", Y: "categories[revenue_share]" } }
          - { id: pareto, region: pareto, kind: lineChart, title: "Cumulative revenue share by product rank", field_bindings: { Category: "products[rank]", Y: "products[cum_share]" } }
          - { id: rules, region: rules, kind: tableEx, title: "Cross-sell rules (colour/city variants removed)", field_bindings: { Values: ["basket_rules[antecedent]", "basket_rules[consequent]", "basket_rules[orders_together]", "basket_rules[confidence]", "basket_rules[lift]"] } }
          - { id: insight, region: insight, kind: textbox, text: "generated", insight_basis: "metrics.descriptive + segments.basket" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: rules, pct_of_content: 48 }, balance_rationale: "Stacked charts left, rules table right." }
    - name: Customers
      role: detail
      archetype: Comparative
      layout_variant: B
      variant_rationale: "Buyers (RFM), all visitors (clusters), and whether they come back (cohorts)."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], rfm: [1, 2, 6, 7], clusters: [1, 7, 6, 11], cohort: [6, 2, 13, 11], insight: [1, 11, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "2.7% of visitors bring 70% of revenue, and few come back" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: rfm, region: rfm, kind: clusteredBarChart, title: "RFM segments: share of buyers vs share of revenue", field_bindings: { Category: "rfm_segments[segment]", Y: ["rfm_segments[buyer_share]", "rfm_segments[revenue_share]"] } }
          - { id: clusters, region: clusters, kind: tableEx, title: "Behaviour clusters (k-means)", field_bindings: { Values: ["behaviour_clusters[name]", "behaviour_clusters[users]", "behaviour_clusters[buyer_rate]", "behaviour_clusters[revenue_share]"] } }
          - { id: cohort, region: cohort, kind: pivotTable, title: "Weekly cohorts: share active again N weeks later", field_bindings: { Rows: "cohort_retention[cohort_week]", Columns: "cohort_retention[week_n]", Values: "_Measures[Retention]" }, color_strategy: gradient }
          - { id: insight, region: insight, kind: textbox, text: "generated", insight_basis: "metrics.segments + diagnostic" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: cohort, pct_of_content: 48 }, balance_rationale: "Segments left, retention matrix right." }
    - name: Purchase propensity
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "The targeting curve is the decision; the table and drivers justify it."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], gains: [1, 2, 7, 11], models: [7, 2, 13, 6], drivers: [7, 6, 13, 11], insight: [1, 11, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "Contact 20% of active users, reach 89% of next-fortnight buyers" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: gains, region: gains, kind: lineChart, title: "Share of buyers found, contacting users from the top score down", subtitle: "January test snapshots (never seen in training). Grey = the hand-written rule.", field_bindings: { Category: "propensity_deciles_test[decile]", Y: "_Measures[Cumulative Share of Buyers]", Legend: "propensity_deciles_test[model]" } }
          - { id: models, region: models, kind: tableEx, title: "Model comparison (test)", field_bindings: { Values: ["propensity_model_comparison[model]", "propensity_model_comparison[roc_auc]", "propensity_model_comparison[pr_auc]", "propensity_model_comparison[top10_recall]", "propensity_model_comparison[top20_recall]"] } }
          - { id: drivers, region: drivers, kind: barChart, title: "What the model relies on", subtitle: "Permutation importance: drop in PR-AUC when a feature is shuffled.", field_bindings: { Category: "propensity_importance[feature]", Y: "propensity_importance[importance]" }, filters: "top 10" }
          - { id: insight, region: insight, kind: textbox, text: "generated", insight_basis: "metrics.propensity" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: gains, pct_of_content: 41 }, balance_rationale: "Curve left; evidence stacked right." }
    - name: Forecast
      role: detail
      archetype: Analytical
      layout_variant: B
      variant_rationale: "One forecast chart with its honest error record."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 6, 2], filters: [6, 1, 9, 2], nav: [9, 1, 13, 2], chart: [1, 2, 9, 11], scores: [9, 2, 13, 11], insight: [1, 11, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "Next fortnight: about 570 orders, with a wide band" }
          - { id: metric_slicer, region: filters, kind: slicer, field_bindings: "forecast_all[metric]", style: dropdown, default: "orders" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: chart, region: chart, kind: lineChart, title: "Daily actuals and 14-day forecast", subtitle: "Holt-Winters (damped trend, weekly season); dashed = 80% band from backtest errors.", field_bindings: { Category: "forecast_all[date]", Y: ["_Measures[Actual]", "_Measures[Forecast]", "_Measures[Forecast Low]", "_Measures[Forecast High]"] } }
          - { id: scores, region: scores, kind: tableEx, title: "Backtest (5 post-holiday weeks, 7-day horizon)", field_bindings: { Values: ["forecast_scores[metric]", "forecast_scores[model]", "forecast_scores[wape]", "forecast_scores[bias]"] } }
          - { id: insight, region: insight, kind: textbox, text: "generated", insight_basis: "metrics.forecast" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: chart, pct_of_content: 55 }, balance_rationale: "Chart dominant; error table beside it." }
    - name: Data quality
      role: detail
      archetype: Narrative
      layout_variant: A
      variant_rationale: "Trust page: test results beside the caveats."
      navigation: [{ element: page_navigator, action: PageNavigation, label: "Sections" }]
      page_background: "#FCFCFB"
      layout_contract:
        canvas: { width: 1920, height: 1080, margin: 32, gutter: 24, snap: 8 }
        grid:
          columns: 12
          rows: 12
          regions: { header: [1, 1, 9, 2], nav: [9, 1, 13, 2], tests: [1, 2, 8, 13], limits: [8, 2, 13, 13] }
        placements:
          - { id: page_title, region: header, kind: textbox, text: "What the pipeline checks, and what this data cannot tell us" }
          - { id: nav, region: nav, kind: pageNavigator }
          - { id: tests, region: tests, kind: tableEx, title: "Data tests (BigQuery, every run)", field_bindings: { Values: ["data_quality[status]", "data_quality[test]", "data_quality[failures]", "data_quality[detail]"] } }
          - { id: limits, region: limits, kind: textbox, text: "generated limitations list" }
        space_audit: { content_cell_count: 132, placed_cell_count: 132, empty_cell_pct: 0, unplaced_regions: [], largest_region: { name: tests, pct_of_content: 58 }, balance_rationale: "Evidence left, caveats right." }
  interaction_pattern:
    drill_targets: []
    cross_filter_rules: "Slicers filter only their own table (no relationships), so no cross-page surprises."
  accessibility:
    alt_text_strategy: "chart title + insight sentence"
    contrast_notes: "#0B0B0B / #52514E on #FCFCFB pass AA; orange and aqua for marks only"
  theme:
    base: "PortfolioEditorial (shared pbir_lib.js)"
    user_overrides: "none"
```

## Implementation notes
- Insight sentences are generated from results/metrics.json at build time (not typed), like the README
- Risks: combo chart with two axes on Overview (column revenue + line conversion) - the dual axis is acceptable here only because the two measures are read separately and both axes are labelled; the forecast band is drawn as two dashed lines (no native band in Power BI line charts)
