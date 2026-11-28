#!/usr/bin/env node
// Generates the GA4Shop Power BI report pages (PBIR) from the approved spec in _brief/report-spec.md.
// Usage: node powerbi/tools/build_report.js powerbi/GA4Shop.Report
// Charts and cards bind to model measures/columns; every sentence comes from powerbi/tools/insights.json,
// which `python -m ga4shop.powerbi_export` generates from results/metrics.json.
'use strict';
const fs = require('fs');
const path = require('path');
const L = require('./pbir_lib');
const { C, M, hid, str, num, bool, color, measure, column, agg, colRef, rect, slot, chrome, container, run, textbox,
  accent, insight, kpiCard, axisFont, gridY, tableObjects, flagColor, catFilter, betweenFilter, topNFilter } = L;

const REPORT = path.resolve(process.argv[2] || path.join(__dirname, '..', 'GA4Shop.Report'));
const I = JSON.parse(fs.readFileSync(path.join(__dirname, 'insights.json'), 'utf8'));
const { pages, page } = L.createReport(10);
const named = (p, displayName) => ({ ...p, displayName });
const legendTop = [{ properties: { show: bool(true), position: str('Top'), fontSize: num(11), labelColor: color(C.muted) } }];
const noLegend = [{ properties: { show: bool(false) } }];
const fillFor = (name, hex) => ({ properties: { fill: color(hex) }, selector: { metadata: `${M}.${name}` } });
const seriesFill = (t, c, value, hex) => ({ properties: { fill: color(hex) },
  selector: { data: [{ scopeId: { Comparison: { ComparisonKind: 0, Left: colRef(t, c), Right: { Literal: { Value: `'${value}'` } } } } }] } });
const GREY = '#9A9893', LIGHT = '#8DB8EC', DARK = '#52514E';
const filters = (...f) => ({ filterConfig: { filters: f } });

function table(key, r, t, cols, title, subtitle, extra = {}, fontSize = 13, sort) {
  return container(hid(key), r, {
    visualType: 'tableEx',
    query: { queryState: { Values: { projections: cols.map(([c, n]) => named(column(t, c), n)) } },
      ...(sort ? { sortDefinition: { sort: [{ field: column(t, sort[0]).field, direction: sort[1] }], isDefaultSort: false } } : {}) },
    objects: tableObjects(fontSize),
    visualContainerObjects: chrome({ title, subtitle, alt: title }),
  }, extra);
}
function bars(key, r, type, t, cat, yField, title, subtitle, { dataPoint = [{ properties: { defaultColor: color(C.blue) } }], sort, extra = {}, labels = true, legend = noLegend, series } = {}) {
  return container(hid(key), r, {
    visualType: type,
    query: { queryState: { Category: { projections: [cat] }, Y: { projections: Array.isArray(yField) ? yField : [yField] },
      ...(series ? { Series: { projections: [series] } } : {}) },
      ...(sort ? { sortDefinition: { sort: [{ field: sort[0].field, direction: sort[1] }], isDefaultSort: false } } : {}) },
    objects: {
      categoryAxis: [{ properties: { ...axisFont, fontSize: num(11), showAxisTitle: bool(false) } }],
      valueAxis: [{ properties: { ...axisFont, ...gridY, showAxisTitle: bool(false), start: num(0) } }],
      dataPoint, legend,
      ...(labels ? { labels: [{ properties: { show: bool(true), fontSize: num(11), color: color(C.text) } }] } : {}),
    },
    visualContainerObjects: chrome({ title, subtitle, alt: title }),
  }, extra);
}

// 1. Overview -----------------------------------------------------------------------------
page('overview', 'Overview', 'OVERVIEW · ALL ROLES', 'Holiday conversion doubled revenue; tracking fixes and carts come next', () => {
  const strip = rect([1, 2, 13, 4]);
  const cards = [
    ['Revenue', 'Revenue', 'Distinct orders, Nov 1 - Jan 25 (not recorded after).'],
    ['Orders', 'Orders', 'Distinct transactions, Nov 1 - Jan 31.'],
    ['Buyers', 'Buyers', 'Users with at least one order.'],
    ['Sessions', 'Sessions', 'user_pseudo_id + ga_session_id.'],
    ['Conversion rate', 'Conversion Rate', 'Sessions with a purchase / sessions.'],
    ['Average order value', 'AOV', 'Revenue / orders (revenue window).'],
  ];
  return [
    ...cards.map((c, i) => kpiCard('overview:k:' + i, slot(strip, i, 6), ...c, 30)),
    container(hid('overview:trend'), rect([1, 4, 7, 11]), {
      visualType: 'lineClusteredColumnComboChart',
      query: { queryState: { Category: { projections: [column('weekly_kpis', 'week_start')] }, Y: { projections: [named(measure('Revenue Weekly'), 'Revenue')] },
        Y2: { projections: [named(measure('Weekly Conversion'), 'Conversion rate')] } } },
      objects: {
        categoryAxis: [{ properties: { ...axisFont, showAxisTitle: bool(false) } }],
        valueAxis: [{ properties: { ...axisFont, ...gridY, showAxisTitle: bool(true), titleText: str('Revenue (columns)'), start: num(0),
          secShow: bool(true), secShowAxisTitle: bool(true), secTitleText: str('Conversion rate (line)'), secStart: num(0) } }],
        dataPoint: [fillFor('Revenue Weekly', C.blue), fillFor('Weekly Conversion', C.orange)],
        lineStyles: [{ properties: { strokeWidth: num(3), showMarker: bool(true), markerSize: num(5) } }],
        legend: legendTop,
      },
      visualContainerObjects: chrome({ title: 'Weekly revenue and conversion rate', subtitle: 'Columns = revenue (weeks after Jan 25 not recorded); line = sessions with a purchase / sessions.', alt: 'Weekly revenue columns with conversion rate line.' }),
    }),
    ...insight('overview:i', rect([1, 11, 7, 13]), I.overview, 'results/metrics.json (descriptive)'),
    ...(() => {
      const r = rect([7, 4, 13, 13]);
      return [
        accent(hid('overview:actions:bar'), { ...r, width: 8 }, C.orange),
        textbox(hid('overview:actions'), { ...r, x: r.x + 8, width: r.width - 8 }, [
          { textRuns: [run('What to do next, ranked', 18, { font: 'Segoe UI Semibold' })] },
          { textRuns: [run('Level 5 - prescriptive. Sized from observed data; where the effect is unknown, value is per percentage point.', 11, { col: C.muted })] },
          ...I.recommendations.flatMap((x) => [
            { textRuns: [run(' ', 5)] },
            { textRuns: [run(`${x.rank}. ${x.action}`, 13, { font: 'Segoe UI Semibold' })] },
            { textRuns: [run(x.value, 11)] },
            { textRuns: [run('Test: ' + x.test, 10, { col: C.muted, italic: true })] },
          ]),
        ], { bg: C.orangeTint, alt: 'Ranked recommendations with value and test design' }),
      ];
    })(),
  ];
});

// 2. Holiday season -----------------------------------------------------------------------
page('season', 'Holiday season', 'LEVELS 1-2 · DESCRIPTIVE + DIAGNOSTIC · DA', 'The peak doubled revenue per day, mostly through conversion', () => [
  container(hid('season:daily'), rect([1, 2, 8, 11]), {
    visualType: 'lineChart',
    query: { queryState: { Category: { projections: [column('daily_kpis', 'date')] }, Y: { projections: [measure('Orders Daily')] } } },
    objects: {
      categoryAxis: [{ properties: { ...axisFont, axisType: str('Scalar'), showAxisTitle: bool(false) } }],
      valueAxis: [{ properties: { ...axisFont, ...gridY, showAxisTitle: bool(false), start: num(0) } }],
      dataPoint: [{ properties: { defaultColor: color(C.blue) } }],
      lineStyles: [{ properties: { strokeWidth: num(2), showMarker: bool(false) } }], legend: noLegend,
    },
    visualContainerObjects: chrome({ title: 'Daily orders', subtitle: 'Distinct orders per day. Peak = Nov 23 - Dec 20 (Thanksgiving to the last pre-Christmas shipping day).', alt: 'Daily orders rising to a December peak then falling.' }),
  }),
  bars('season:tree', rect([8, 2, 13, 7]), 'clusteredBarChart', 'kpi_tree', column('kpi_tree', 'driver'), named(agg('kpi_tree', 'share_of_change', 'Sum'), 'Share of the lift'),
    'What drove the extra revenue per day', 'Revenue = sessions x conversion x AOV; log share of the change, peak vs pre-peak.',
    { dataPoint: [{ properties: { defaultColor: color(C.orange) } }] }),
  table('season:periods', rect([8, 7, 13, 11]), 'periods',
    [['period', 'Period'], ['sessions_per_day', 'Sessions/day'], ['conversion_rate', 'Conversion'], ['aov_usd', 'AOV'], ['revenue_per_day', 'Revenue/day']],
    'Season periods', 'Revenue window ends Jan 25.', {}, 12, ['period', 'Ascending']),
  ...insight('season:i', rect([1, 11, 13, 13]), I.season, 'periods.csv, metrics.json (diagnostic.peak_vs_prepeak_conversion)'),
]);

// 3. Channels -------------------------------------------------------------------------------
page('channels', 'Channels', 'LEVEL 2 · DIAGNOSTIC · DA + DE', 'A third of revenue is credited to the store\'s own pages', () => [
  bars('channels:bars', rect([1, 2, 6, 11]), 'clusteredBarChart', 'channels', column('channels', 'channel'), named(agg('channels', 'revenue_share', 'Sum'), 'Revenue share'),
    'Revenue share by channel, as tracked', 'Orange = tracking artefacts: Internal referral (self-referral) and Unassigned (no source).',
    { dataPoint: [{ properties: { defaultColor: color(C.blue) } }, flagColor('channels', 'is_tracking_artefact', C.orange, C.blue)],
      sort: [agg('channels', 'revenue_share', 'Sum'), 'Descending'] }),
  table('channels:table', rect([6, 2, 13, 11]), 'channels',
    [['channel', 'Channel'], ['sessions', 'Sessions'], ['engaged_rate', 'Engaged'], ['conversion_rate', 'Conversion'],
     ['cr_low', 'CI low'], ['cr_high', 'CI high'], ['revenue_per_session', 'Revenue/session'], ['revenue_share', 'Revenue share']],
    'Channel quality (revenue window)', 'Conversion with a 95% Wilson interval. Channel = first source/medium in the session.', {}, 13, ['revenue_share', 'Descending']),
  ...insight('channels:i', rect([1, 11, 13, 13]), I.channels, 'channels.csv; data_quality.csv', C.orange),
]);

// 4. Attribution ------------------------------------------------------------------------------
page('attribution', 'Attribution', 'LEVEL 4 · ATTRIBUTION · DS', 'Fixing self-referral moves credit back to Organic Search and Direct', () => {
  const models = [['Last click', C.blue], ['First click', LIGHT], ['Linear', GREY], ['Position-based (40/20/40)', DARK], ['Markov chain (data-driven)', C.aqua]];
  return [
    bars('attribution:models', rect([1, 2, 9, 13]), 'clusteredBarChart', 'attribution', column('attribution', 'channel'), measure('Conversion Share'),
      'Share of first orders credited to each channel, by model (self-referral corrected)',
      'Internal referral touches re-labelled with the user\'s previous channel. Markov = removal effect of a first-order chain.',
      { dataPoint: models.map(([v, h]) => seriesFill('attribution', 'model', v, h)), legend: legendTop, labels: false,
        series: column('attribution', 'model'), sort: [measure('Conversion Share'), 'Descending'],
        // corrected view only; drop channels with no credit (the single 'Other' session)
        extra: filters(catFilter('attribution:view', 'attribution', 'view', "'internal removed'"),
          betweenFilter('attribution:min', 'attribution', 'conversion_share', '0.001D', '1D')) }),
    bars('attribution:views', rect([9, 2, 13, 8]), 'clusteredBarChart', 'attribution', column('attribution', 'channel'), measure('Conversion Share'),
      'Last click: as tracked vs corrected', 'Orange = as GA4 reports it; blue = self-referral re-labelled.',
      { dataPoint: [seriesFill('attribution', 'view', 'as tracked', C.orange), seriesFill('attribution', 'view', 'internal removed', C.blue)],
        legend: legendTop, labels: false, series: column('attribution', 'view'), sort: [measure('Conversion Share'), 'Descending'],
        extra: filters(catFilter('attribution:lc', 'attribution', 'model', "'Last click'"), betweenFilter('attribution:min2', 'attribution', 'conversion_share', '0.001D', '1D')) }),
    ...insight('attribution:i', rect([9, 8, 13, 13]), I.attribution, 'attribution.csv (results/tables)'),
  ];
});

// 5. Funnel ---------------------------------------------------------------------------------------
page('funnel', 'Funnel', 'LEVEL 2 · DIAGNOSTIC · DA', 'Most visitors leave before the cart; returning users convert 4.6x', () => {
  const gaps = rect([10, 2, 13, 11]);
  return [
    bars('funnel:all', rect([1, 2, 6, 11]), 'clusteredBarChart', 'funnel', column('funnel', 'step'), named(agg('funnel', 'rate_of_sessions', 'Sum'), 'Share of sessions'),
      'Session funnel', 'Share of all sessions reaching each step in order (purchase = after checkout in the same session).',
      { sort: [column('funnel', 'step'), 'Ascending'], extra: filters(catFilter('funnel:all:dim', 'funnel', 'dimension', "'All'")) }),
    bars('funnel:seg', rect([6, 2, 10, 11]), 'clusteredColumnChart', 'funnel', column('funnel', 'step'), named(agg('funnel', 'step_conversion', 'Sum'), 'Step conversion'),
      'Step conversion: new vs returning', 'Share of sessions at the previous step that reach this one.',
      { dataPoint: [seriesFill('funnel', 'segment', 'New user', C.orange), seriesFill('funnel', 'segment', 'Returning user', C.blue)],
        legend: legendTop, series: column('funnel', 'segment'), sort: [column('funnel', 'step'), 'Ascending'],
        extra: filters(catFilter('funnel:seg:dim', 'funnel', 'dimension', "'User type'")) }),
    kpiCard('funnel:gap1', slot(gaps, 0, 2), 'Purchases with no tracked checkout', 'Purchases Without Checkout', 'Share of purchase sessions with no begin_checkout event: a tracking gap.', 30),
    kpiCard('funnel:gap2', slot(gaps, 1, 2), 'Cart users who bought within 7 days', 'Cart Users Bought 7d', 'User level, so tracking gaps inside a session do not hide the sale.', 30),
    ...insight('funnel:i', rect([1, 11, 13, 13]), I.funnel, 'funnel.csv; metrics.json (diagnostic)'),
  ];
});

// 6. Products and basket -------------------------------------------------------------------------
page('products', 'Products and basket', 'LEVELS 1 + 4 · DESCRIPTIVE + BASKET · DA + DS', 'Apparel is half the revenue; genuine cross-sell pairs are few', () => [
  bars('products:cats', rect([1, 2, 6, 7]), 'clusteredBarChart', 'categories', column('categories', 'item_category'), named(agg('categories', 'revenue_share', 'Sum'), 'Revenue share'),
    'Revenue share by category (top 8)', 'Item revenue, Nov 1 - Jan 25.',
    { sort: [agg('categories', 'revenue_share', 'Sum'), 'Descending'], extra: filters(topNFilter('products:cats:top', 'categories', 'item_category', 'revenue_share', 8)) }),
  container(hid('products:pareto'), rect([1, 7, 6, 11]), {
    visualType: 'lineChart',
    query: { queryState: { Category: { projections: [column('products', 'rank')] }, Y: { projections: [named(agg('products', 'cum_share', 'Max'), 'Cumulative share')] } } },
    objects: {
      categoryAxis: [{ properties: { ...axisFont, axisType: str('Scalar'), showAxisTitle: bool(true), titleText: str('Products ranked by revenue') } }],
      valueAxis: [{ properties: { ...axisFont, ...gridY, showAxisTitle: bool(false), start: num(0), end: num(1) } }],
      dataPoint: [{ properties: { defaultColor: color(C.blue) } }], lineStyles: [{ properties: { strokeWidth: num(2), showMarker: bool(false) } }], legend: noLegend,
    },
    visualContainerObjects: chrome({ title: 'Cumulative revenue share by product rank', subtitle: 'Pareto curve over 963 products sold.', alt: 'Pareto curve of product revenue.' }),
  }),
  table('products:rules', rect([6, 2, 13, 11]), 'basket_rules',
    [['antecedent', 'If the basket has'], ['consequent', 'it also tends to have'], ['orders_together', 'Orders'], ['confidence', 'Confidence'], ['lift', 'Lift']],
    'Cross-sell rules (colour / city variants removed)', 'Pairs in 15+ orders. Lift = how much more often they sell together than by chance.', {}, 13, ['lift', 'Descending']),
  ...insight('products:i', rect([1, 11, 13, 13]), I.products, 'categories.csv, products.csv, basket_rules.csv'),
]);

// 7. Customers --------------------------------------------------------------------------------------
page('customers', 'Customers', 'LEVEL 4 · SEGMENTATION · DS', 'Under 3% of engaged visitors bring 70% of revenue, and few come back', () => [
  bars('customers:rfm', rect([1, 2, 6, 7]), 'clusteredBarChart', 'rfm_segments', column('rfm_segments', 'segment'),
    [named(agg('rfm_segments', 'buyer_share', 'Sum'), 'Share of buyers'), named(agg('rfm_segments', 'revenue_share', 'Sum'), 'Share of revenue')],
    'RFM segments: share of buyers vs share of revenue', 'Recency and monetary quintiles; frequency scored on order count.',
    { dataPoint: [{ properties: { fill: color(GREY) }, selector: { metadata: 'Sum(rfm_segments.buyer_share)' } },
      { properties: { fill: color(C.blue) }, selector: { metadata: 'Sum(rfm_segments.revenue_share)' } }], legend: legendTop, labels: false,
      sort: [agg('rfm_segments', 'revenue_share', 'Sum'), 'Descending'] }),
  table('customers:clusters', rect([1, 7, 6, 11]), 'behaviour_clusters',
    [['name', 'Cluster'], ['users', 'Users'], ['buyer_rate', 'Bought'], ['revenue_share', 'Revenue share']],
    'Behaviour clusters (k-means, k = 4 by silhouette)', 'Engaged visitors, on sessions, views, carts, searches, engagement.', {}, 13, ['buyer_rate', 'Descending']),
  container(hid('customers:cohort'), rect([6, 2, 13, 11]), {
    visualType: 'pivotTable',
    query: { queryState: { Rows: { projections: [named(column('cohort_retention', 'cohort_week'), 'Cohort (week of first visit)')] },
      Columns: { projections: [named(column('cohort_retention', 'week_n'), 'Weeks later')] },
      Values: { projections: [measure('Retention')] } } },
    objects: {
      columnHeaders: [{ properties: { fontFamily: str('Segoe UI Semibold'), fontSize: num(11), fontColor: color(C.text), backColor: color(C.card), alignment: str('Center') } }],
      rowHeaders: [{ properties: { fontFamily: str('Segoe UI'), fontSize: num(11), fontColor: color(C.muted) } }],
      values: [{ properties: { fontFamily: str('Segoe UI'), fontSize: num(11) } },
        { properties: { backColor: { solid: { color: { expr: { FillRule: { Input: measure('Retention').field, FillRule: { linearGradient2: {
          min: { color: { Literal: { Value: `'${C.card}'` } } }, max: { color: { Literal: { Value: `'${LIGHT}'` } } },
          nullColoringStrategy: { strategy: { Literal: { Value: "'noColor'" } } } } } } } } } } },
          selector: { data: [{ dataViewWildcard: { matchingOption: 1 } }], metadata: measure('Retention').queryRef } }],
      subTotals: [{ properties: { rowSubtotals: bool(false), columnSubtotals: bool(false) } }],
    },
    visualContainerObjects: chrome({ title: 'Weekly cohorts: share of new visitors active again N weeks later', subtitle: 'Cohort = week of first visit. Week 0 omitted (100%).', alt: 'Cohort retention matrix.' }),
  }, filters(betweenFilter('customers:cohort:wk', 'cohort_retention', 'week_n', '1L', '12L'))),
  ...insight('customers:i', rect([1, 11, 13, 13]), I.customers, 'rfm_segments.csv, behaviour_clusters.csv, cohort_retention.csv'),
]);

// 8. Purchase propensity ------------------------------------------------------------------------------
page('propensity', 'Purchase propensity', 'LEVEL 3 · PREDICTIVE · DS', 'Contact 20% of active users, reach 89% of next-fortnight buyers', () => [
  container(hid('propensity:gains'), rect([1, 2, 7, 11]), {
    visualType: 'lineChart',
    query: { queryState: { Category: { projections: [column('propensity_deciles_test', 'decile')] }, Y: { projections: [measure('Cumulative Share of Buyers')] },
      Series: { projections: [column('propensity_deciles_test', 'model')] } } },
    objects: {
      categoryAxis: [{ properties: { ...axisFont, axisType: str('Scalar'), showAxisTitle: bool(true), titleText: str('Deciles of users contacted, highest score first') } }],
      valueAxis: [{ properties: { ...axisFont, ...gridY, showAxisTitle: bool(false), start: num(0), end: num(1) } }],
      dataPoint: [seriesFill('propensity_deciles_test', 'model', 'Gradient boosting', C.orange), seriesFill('propensity_deciles_test', 'model', 'Rule (no model)', GREY),
        seriesFill('propensity_deciles_test', 'model', 'Random', LIGHT)],
      lineStyles: [{ properties: { strokeWidth: num(3), showMarker: bool(true), markerSize: num(5) } }], legend: legendTop,
    },
    visualContainerObjects: chrome({ title: 'Share of next-14-day buyers found, contacting from the top score down', subtitle: 'January test snapshots the model never saw. Grey = hand-written rule; light blue = random.', alt: 'Gains curve: model above rule above random.' }),
  }),
  table('propensity:models', rect([7, 2, 13, 6]), 'propensity_model_comparison',
    [['model', 'Model'], ['roc_auc', 'ROC-AUC'], ['pr_auc', 'PR-AUC'], ['top10_recall', 'Buyers in top 10%'], ['top20_recall', 'Buyers in top 20%']],
    'Model comparison on the test weeks', 'Base rate 0.14%: PR-AUC is judged against that.', {}, 13, ['pr_auc', 'Descending']),
  bars('propensity:imp', rect([7, 6, 13, 11]), 'clusteredBarChart', 'propensity_importance', column('propensity_importance', 'feature'),
    named(agg('propensity_importance', 'importance', 'Sum'), 'Importance'), 'What the model relies on (top 8)',
    'Permutation importance: drop in PR-AUC when the feature is shuffled.',
    { sort: [agg('propensity_importance', 'importance', 'Sum'), 'Descending'], labels: false,
      extra: filters(topNFilter('propensity:imp:top', 'propensity_importance', 'feature', 'importance', 8)) }),
  ...insight('propensity:i', rect([1, 11, 13, 13]), I.propensity, 'propensity_*.csv; docs/03_model_card.md', C.orange),
]);

// 9. Forecast --------------------------------------------------------------------------------------------
page('forecast', 'Forecast', 'LEVEL 3 · PREDICTIVE · DS', 'Next fortnight: about 570 orders, inside a wide band', () => {
  const fc = (key, r, metric, title) => container(hid(key), r, {
    visualType: 'lineChart',
    query: { queryState: { Category: { projections: [column('forecast_all', 'date')] },
      Y: { projections: [measure('Actual'), measure('Forecast'), measure('Forecast Low'), measure('Forecast High')] } } },
    objects: {
      categoryAxis: [{ properties: { ...axisFont, axisType: str('Scalar'), showAxisTitle: bool(false) } }],
      valueAxis: [{ properties: { ...axisFont, ...gridY, showAxisTitle: bool(false), start: num(0) } }],
      dataPoint: [fillFor('Actual', C.blue), fillFor('Forecast', C.orange), fillFor('Forecast Low', '#F5C4AF'), fillFor('Forecast High', '#F5C4AF')],
      lineStyles: [{ properties: { strokeWidth: num(2), showMarker: bool(false) } },
        { properties: { strokeWidth: num(1), lineStyle: str('dashed') }, selector: { metadata: `${M}.Forecast Low` } },
        { properties: { strokeWidth: num(1), lineStyle: str('dashed') }, selector: { metadata: `${M}.Forecast High` } }],
      legend: legendTop,
    },
    visualContainerObjects: chrome({ title, subtitle: 'Holt-Winters (damped trend, weekly season) on log counts; dashed = 80% band from backtest errors.', alt: title }),
  }, filters(catFilter(key + ':m', 'forecast_all', 'metric', `'${metric}'`)));
  return [
    fc('forecast:orders', rect([1, 2, 9, 7]), 'orders', 'Daily orders: actual and 14-day forecast'),
    fc('forecast:sessions', rect([1, 7, 9, 11]), 'sessions', 'Daily sessions: actual and 14-day forecast'),
    table('forecast:scores', rect([9, 2, 13, 11]), 'forecast_scores',
      [['metric', 'Metric'], ['model', 'Model'], ['wape', 'WAPE'], ['bias', 'Bias']],
      'Backtest: 5 post-holiday weeks, 7-day horizon', 'WAPE = absolute error / actual. Lower is better.', {}, 13, ['wape', 'Ascending']),
    ...insight('forecast:i', rect([1, 11, 13, 13]), I.forecast, 'forecast_*.csv (results/tables)'),
  ];
});

// 10. Data quality ------------------------------------------------------------------------------------------
page('quality', 'Data quality', 'DATA ENGINEERING · DE', 'What the pipeline checks, and what this data cannot tell us', () => {
  const lim = rect([8, 2, 13, 13]);
  return [
    table('quality:tests', rect([1, 2, 8, 13]), 'data_quality',
      [['status', 'Status'], ['test', 'Test (BigQuery, every run)'], ['failures', 'Rows flagged'], ['detail', 'Reference value']],
      'Data tests', 'Error-level tests stop the pipeline; WARN = known export flaw, reported with its size.', {}, 12, ['status', 'Descending']),
    accent(hid('quality:bar'), { ...lim, width: 8 }, C.orange),
    textbox(hid('quality:limits'), { ...lim, x: lim.x + 8, width: lim.width - 8 }, [
      { textRuns: [run('Limitations', 18, { font: 'Segoe UI Semibold' })] },
      ...I.limits.flatMap((t) => [{ textRuns: [run(' ', 6)] }, { textRuns: [run(t, 13)], listType: 'bullet', indent: 1 }]),
      { textRuns: [run(' ', 6)] },
      { textRuns: [run('Source: results/data_quality.csv; docs/02_data_model.md', 10, { col: C.muted, italic: true })] },
    ], { bg: C.card, alt: 'Limitations of the GA4 sample' }),
  ];
});

L.writeReport(REPORT, pages);
