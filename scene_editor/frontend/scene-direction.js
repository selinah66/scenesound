(() => {
  'use strict';

  const layerTypes = [
    {category: 'Ambience', words: 'ambi[ea]nce|ambient (?:bed|sound|track)|room tone|background sound(?:s)?'},
    {category: 'Action & Foley', words: '(?:action (?:&|and) )?foley|sound effects?|sfx|footsteps?|door (?:slams?|creaks?)'},
    {category: 'Music', words: 'music|scores?|instrumentals?'},
  ];
  const restriction = /\b(?:no|without|exclude|avoid|omit|don't (?:add|include|use)|do not (?:add|include|use))\b/i;
  const request = /\b(?:let['’]s (?:do|make|add|use|generate|try)|(?:i|we) (?:want|need|would like)|please|generate|create|compose|make|add|include|give me)\b/i;

  function mentionedLayers(text) {
    return layerTypes
      .map(({category, words}) => ({category, index: text.search(new RegExp(`\\b(?:${words})\\b`, 'i'))}))
      .filter(({index}) => index >= 0)
      .sort((a, b) => a.index - b.index)
      .map(({category}) => category);
  }

  function layerIntent(scene) {
    const requested = new Set();
    const excluded = new Set();
    const exclusive = new Set();

    for (const clause of scene.split(/[.!?;\n]+|\b(?:but|instead)\b|,\s*(?=(?:only|just|please|i want|we want)\b)/i)) {
      const negative = clause.search(restriction);
      const positive = negative < 0 ? clause : clause.slice(0, negative);
      if (negative >= 0) mentionedLayers(clause.slice(negative)).forEach(type => excluded.add(type));

      const onlyPrefix = positive.match(/\b(?:only|just)\s+([\w\s&-]{1,80})/i);
      const onlyTypes = onlyPrefix ? mentionedLayers(onlyPrefix[1]) : [];
      for (const {category, words} of layerTypes) {
        const onlySuffix = new RegExp(`\\b(?:${words})\\s+only\\b`, 'i');
        if (onlySuffix.test(positive)) onlyTypes.push(category);
      }
      onlyTypes.forEach(type => exclusive.add(type));

      const directive = positive.match(request);
      if (directive) mentionedLayers(positive.slice(directive.index + directive[0].length)).forEach(type => requested.add(type));
      // A standalone brief such as "12-second orchestral score" is also a request.
      if (/^\s*(?:\d+[- ]seconds?\s+)?(?:instrumental|orchestral|cinematic|background)\s+(?:[\w-]+\s+){0,3}(?:score|music|ambience|foley)\b/i.test(positive)) {
        mentionedLayers(positive).forEach(type => requested.add(type));
      }
    }

    const chosen = [...(exclusive.size ? exclusive : requested)].filter(type => !excluded.has(type));
    const omitted = layerTypes.map(({category}) => category).filter(type => excluded.has(type) || (exclusive.size && !chosen.includes(type)));
    return {requested: chosen, excluded: omitted};
  }

  function statedMood(scene) {
    const moods = [
      {pattern: /\b(?:melanchol(?:y|ic|ia)|wistful|mournful|grief|grieving|sad(?:ness)?|sorrowful)\b/i, label: 'Melancholic', point: [-69, -57]},
      {pattern: /\b(?:calm|peaceful|tranquil|relaxing)\b/i, label: 'Calm', point: [63, -62]},
      {pattern: /\b(?:tense|suspenseful|anxious|urgent)\b/i, label: 'Tense', point: [-65, 57]},
    ];
    const directed = scene.match(/\b(?:feel(?:ing)?|mood|tone)\s+(?:should be\s+|is\s+|like\s+)?([^.!?;,]+)/gi) || [];
    for (const phrase of directed) {
      const mood = moods.find(({pattern}) => pattern.test(phrase));
      if (mood) return mood;
    }
    return moods.find(({pattern}) => pattern.test(scene)) || null;
  }

  window.SceneSoundDirection = {layerIntent, statedMood};
})();
