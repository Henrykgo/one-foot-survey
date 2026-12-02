/**
 * One-foot jumper survey: builds the whole Google Form in one run.
 *
 * How to use:
 *   1. Go to script.google.com > New project.
 *   2. Delete the sample code, paste this whole file in, and save.
 *   3. Check the function dropdown next to Run says `buildOneFootSurvey`
 *      (it should be the only choice), then press Run.
 *   4. Approve the Google permission prompt (Forms + Sheets).
 *   5. Open View > Logs (or the Execution log) for the edit link, the public
 *      link and the responses sheet link.
 *
 * Each run creates a NEW form, so run it once. If you need to rebuild, delete
 * the old form and sheet from Drive first.
 */

var FORM_TITLE = 'One-foot jumper survey (2 minutes, anonymous)';

var FORM_INTRO = [
  "I'm a one-foot jumper myself, and I haven't seen much data specifically on " +
    "one-foot jumping. I'm curious how strong one-foot jumpers really are, so " +
    "I'm collecting strength and jump numbers to find out.",
  '',
  "• It's anonymous: no names or emails.",
  "• I'll share the results in my videos and future training content.",
  '• Please answer only if you are 18 or older.',
  "• Leave a question blank if you've never measured it."
].join('\n');

var CONFIRMATION =
  'Thanks. Results will be posted on my Instagram once enough jumpers have answered.';

var RESPONSES_SHEET_NAME = 'One-foot survey responses';

var PAGE_HELP =
  'All-time bests. Height, body weight and your one-foot vertical are required. ' +
  "Skip any other jump or lift you don't do or have never measured.";

/** Labels for each unit path. */
var UNITS = {
  metric: {
    choice: 'kg and cm',
    length: 'cm',
    mass: 'kg',
    heightHint: 'In cm, e.g. 178',
    // Vertical bands: "Under 60 cm", "60–64 cm" ... "115–119 cm", "120 cm or more"
    vertBands: { from: 60, to: 120, step: 5 }
  },
  imperial: {
    choice: 'lb and inches',
    length: 'in',
    mass: 'lb',
    // Height is a feet-and-inches dropdown here, the way people usually give it.
    heightFeetInches: { from: 58, to: 86 }, // 4'10" to 7'2", in total inches
    // 2 in = 5.08 cm, so these line up with the cm bands:
    // "Under 24 in", "24–25 in" ... "46–47 in", "48 in or more"
    vertBands: { from: 24, to: 48, step: 2 }
  }
};

/**
 * Builds the dropdown labels for the vertical questions: an open band at the
 * bottom, fixed-width bands in between, and an open band at the top. Labels
 * use whole numbers ("38–39 in"); the question hint tells people to round
 * down, so a half-inch answer like 39.5 in goes in 38–39 in.
 */
function vertBandLabels_(u) {
  var b = u.vertBands;
  var labels = ['Under ' + b.from + ' ' + u.length];
  for (var lo = b.from; lo < b.to; lo += b.step) {
    labels.push(lo + '–' + (lo + b.step - 1) + ' ' + u.length);
  }
  labels.push(b.to + ' ' + u.length + ' or more');
  return labels;
}

/** Turns total inches into a height label, e.g. 70 -> 5'10". */
function feetInches_(totalInches) {
  return Math.floor(totalInches / 12) + "'" + (totalInches % 12) + '"';
}

/** Height dropdown labels: "Under 4'10"", 4'10" ... 7'2", "Over 7'2"". */
function heightLabels_(range) {
  var labels = ['Under ' + feetInches_(range.from)];
  for (var h = range.from; h <= range.to; h++) labels.push(feetInches_(h));
  labels.push('Over ' + feetInches_(range.to));
  return labels;
}

/**
 * Allowed [min, max] for each numeric answer, in kg and cm.
 * The lb/inch ranges are converted from these automatically (see toImperial_),
 * so you only set them once. A measure left as null gets no range check.
 */
var METRIC_RANGES = {
  // Wide enough for elite athletes, tight enough to catch typos
  // (an extra zero) and lb answers typed on the kg page.
  height: [140, 230],
  bodyWeight: [40, 200],
  backSquat: [20, 400],
  powerClean: [20, 250],
  hangPowerClean: [20, 250]
};

var CM_PER_IN = 2.54;
var LB_PER_KG = 2.20462;

/** Which measures are lengths (cm/in); everything else is a mass (kg/lb). */
var LENGTH_MEASURES = { height: true };

/**
 * Converts the metric ranges to lb/inches, rounding the min down and the max
 * up so a value that passes in one unit can't fail in the other.
 */
function toImperial_(metricRanges) {
  var out = {};
  Object.keys(metricRanges).forEach(function (key) {
    var r = metricRanges[key];
    if (!r) {
      out[key] = null;
      return;
    }
    var factor = LENGTH_MEASURES[key] ? 1 / CM_PER_IN : LB_PER_KG;
    out[key] = [Math.floor(r[0] * factor), Math.ceil(r[1] * factor)];
  });
  return out;
}

function buildOneFootSurvey() {
  var form = FormApp.create(FORM_TITLE);
  form
    .setDescription(FORM_INTRO)
    .setCollectEmail(false)
    .setLimitOneResponsePerUser(false)
    .setAllowResponseEdits(false)
    .setShowLinkToRespondAgain(false)
    .setProgressBar(false)
    .setConfirmationMessage(CONFIRMATION);

  // Only Google Workspace accounts have this setting; on a personal Gmail
  // account it throws, and sign-in is already not required there.
  try {
    form.setRequireLogin(false);
  } catch (e) {
    Logger.log('setRequireLogin skipped (personal account): ' + e.message);
  }

  // ---- Page 1: age check, about you, units ----
  // These don't depend on units, so they're asked once, before the branch.
  form
    .addCheckboxItem()
    .setTitle('I confirm I am 18 or older')
    .setChoiceValues(['Yes, I am 18 or older'])
    .setRequired(true);

  form
    .addMultipleChoiceItem()
    .setTitle('Sex')
    .setChoiceValues(['Male', 'Female', 'Prefer not to say'])
    .setRequired(true);

  form
    .addCheckboxItem()
    .setTitle('Which sports have you played before? (optional)')
    .setHelpText('Tick any that apply, or leave blank.')
    .setChoiceValues([
      'Basketball',
      'Volleyball',
      'High jump',
      'Long jump or triple jump',
      'Dunking'
    ])
    .showOtherOption(true);

  // The two choices are pointed at the unit pages further down, once those exist.
  var unitQuestion = form
    .addMultipleChoiceItem()
    .setTitle('Which units will you answer in?')
    .setRequired(true);

  // ---- Page 2: kg and cm ----
  var metricPage = form
    .addPageBreakItem()
    .setTitle('Your numbers (kg and cm)')
    .setHelpText(PAGE_HELP);
  var metricContactQuestion = addUnitSection_(form, UNITS.metric, METRIC_RANGES);

  // ---- Page 3: lb and inches ----
  // A page break's "go to" applies to the page BEFORE it. Setting SUBMIT here
  // makes the kg/cm page end the form, so metric responders never see page 3.
  var imperialPage = form
    .addPageBreakItem()
    .setTitle('Your numbers (lb and inches)')
    .setHelpText(PAGE_HELP)
    .setGoToPage(FormApp.PageNavigationType.SUBMIT);
  var imperialContactQuestion = addUnitSection_(form, UNITS.imperial, toImperial_(METRIC_RANGES));

  // ---- Page 4: contact details, only for people who answered Yes ----
  // Google Forms can't make one question required based on a checkbox, so
  // the handle lives on its own page that only a "Yes" leads to. Everything
  // on this page is required, so a Yes always comes with a handle.
  var contactPage = form
    .addPageBreakItem()
    .setTitle('Your Instagram handle')
    .setHelpText('Kept separate from your numbers. Only used for what you tick below.')
    .setGoToPage(FormApp.PageNavigationType.SUBMIT);

  form
    .addTextItem()
    .setTitle('Instagram handle')
    .setHelpText('e.g. @yourname')
    .setRequired(true)
    .setValidation(
      FormApp.createTextValidation()
        .setHelpText('Please enter a valid Instagram handle, e.g. @yourname.')
        .requireTextMatchesPattern('^@?[A-Za-z0-9._]{1,30}$')
        .build()
    );

  form
    .addCheckboxItem()
    .setTitle('What are you OK with?')
    .setHelpText('Tick one or both.')
    .setChoiceValues(['OK to contact me', 'OK to feature my numbers by name'])
    .setRequired(true);

  // Choices can only point at page breaks that already exist, so set them last.
  unitQuestion.setChoices([
    unitQuestion.createChoice(UNITS.metric.choice, metricPage),
    unitQuestion.createChoice(UNITS.imperial.choice, imperialPage)
  ]);
  [metricContactQuestion, imperialContactQuestion].forEach(function (q) {
    q.setChoices([
      q.createChoice('No, keep me anonymous', FormApp.PageNavigationType.SUBMIT),
      q.createChoice('Yes', contactPage)
    ]);
  });

  // ---- Responses go to a new Google Sheet ----
  var sheet = SpreadsheetApp.create(RESPONSES_SHEET_NAME);
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  Logger.log('Edit the form:   ' + form.getEditUrl());
  Logger.log('Public link:     ' + form.getPublishedUrl());
  Logger.log('Responses sheet: ' + sheet.getUrl());
}

/**
 * Adds questions 5-12 for one unit system. The kg/cm and lb/in pages both
 * come from here, so they always have the same questions in the same order.
 * Returns the closing "Can I contact you?" question so its choices can be
 * pointed at the contact page.
 */
function addUnitSection_(form, u, ranges) {
  if (u.heightFeetInches) {
    form
      .addListItem()
      .setTitle('Height')
      .setChoiceValues(heightLabels_(u.heightFeetInches))
      .setRequired(true);
  } else {
    addNumber_(form, 'Height (' + u.length + ')', u.heightHint, ranges.height, true);
  }
  addNumber_(form, 'Body weight (' + u.mass + ')', '', ranges.bodyWeight, true);

  var roundHint = 'Round down to a whole number (e.g. 39.5 → 39).';
  var vertHint =
    'Highest touch when jumping minus standing reach. ' +
    roundHint +
    " Leave blank if you've never measured it.";
  var liftHint = "Leave blank if you don't do this lift or have never tested a 1-rep max.";
  var bands = vertBandLabels_(u);

  // The one question the whole survey is about, so it's required. Estimates
  // are allowed, and "No idea" keeps made-up answers out of the data.
  form
    .addListItem()
    .setTitle('Your best one-foot vertical, with a run-up')
    .setHelpText(
      'Measured if you can, otherwise your best estimate. Highest touch when jumping ' +
        'minus standing reach. ' +
        roundHint +
        ' Every level helps: low numbers are just as useful as high ones.'
    )
    .setChoiceValues(bands.concat(['No idea']))
    .setRequired(true);
  form
    .addListItem()
    .setTitle('Highest measured two-foot vertical, with a run-up (optional)')
    .setHelpText(vertHint)
    .setChoiceValues(bands);

  addNumber_(
    form,
    'Best back squat, one rep in ' + u.mass + ' (optional)',
    'To at least parallel (hip crease level with or below the top of the knee). ' + liftHint,
    ranges.backSquat,
    false
  );
  addNumber_(
    form,
    'Best power clean, one rep in ' + u.mass + ' (optional)',
    'Bar starts on the floor and is caught above a parallel squat. ' + liftHint,
    ranges.powerClean,
    false
  );
  addNumber_(
    form,
    'Best hang power clean, one rep in ' + u.mass + ' (optional)',
    'Bar starts from a standing position, lowered to around the knees, and is caught ' +
      'above a parallel squat. ' + liftHint,
    ranges.hangPowerClean,
    false
  );

  form
    .addTextItem()
    .setTitle('What 1–3 things helped your one-foot jump the most? (optional)')
    .setHelpText('e.g. a lift, plyos, sprinting, losing weight, technique, just playing')
    .setRequired(false);

  // Its Yes/No choices are pointed at the contact page once that page exists,
  // so it's returned to buildOneFootSurvey to finish.
  return form
    .addMultipleChoiceItem()
    .setTitle('Can I contact you or feature your numbers by name?')
    .setHelpText('Answer No to stay fully anonymous.')
    .setRequired(true);
}

/** A short-answer question that only accepts a number, optionally within [min, max]. */
function addNumber_(form, title, help, range, required) {
  var item = form.addTextItem().setTitle(title).setRequired(required);
  if (help) item.setHelpText(help);

  var rule = FormApp.createTextValidation();
  if (range) {
    rule
      .setHelpText('Please enter a number between ' + range[0] + ' and ' + range[1] + '.')
      .requireNumberBetween(range[0], range[1]);
  } else {
    rule.setHelpText('Please enter a number only, without units.').requireNumber();
  }
  item.setValidation(rule.build());
  return item;
}
