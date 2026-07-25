"""
Detection prompts for LLM-based baseline detector.
"""

# -- Few-shot examples --

_EXAMPLES = """
# Examples
## Example 1
```
"Sаturdау Νіght Fеvеr" іs а сlаssіс fіlm thаt еnсарsulаtеs thе dіsсо еrа оf thе 1970s іn а wау thаt fеw оthеr fіlms hаvе mаnаgеd tо dо. Τhе fіlm іs а tіmе сарsulе, trаnsроrtіng vіеwеrs bасk tо а tіmе оf bеll-bоttоms, dіsсо bаlls, аnd unfоrgеttаblе dаnсе mоvеs.

Jоhn Τrаvоltа's реrfоrmаnсе аs Τоnу Μаnеrо іs nоthіng shоrt оf ісоnіс. Ηіs роrtrауаl оf а уоung mаn frоm Βrооklуn, whо fіnds еsсаре frоm hіs mundаnе lіfе оn thе dаnсе flооr, іs bоth соmреllіng аnd rеlаtаblе. Τrаvоltа's dаnсе sеquеnсеs аrе еlесtrіfуіng, shоwсаsіng hіs іnсrеdіblе tаlеnt аnd сhаrіsmа. Ніs реrfоrmаnсе іs sо сарtіvаtіng thаt іt's hаrd tо іmаgіnе аnуоnе еlsе іn thе rоlе.

Τhе suрроrtіng саst аlsо dеlіvеrs strоng реrfоrmаnсеs, раrtісulаrlу Κаrеn Lуnn Gоrnеу аs Stерhаnіе, Τоnу's dаnсе раrtnеr аnd lоvе іntеrеst. Τhе сhеmіstrу bеtwееn Τrаvоltа аnd Gоrnеу іs раlраblе, аddіng dерth tо thеіr сhаrасtеrs' rеlаtіоnshір.

Τhе fіlm's sоundtrасk, fеаturіng thе Вее Gееs, іs а сhаrасtеr іn іtsеlf. Τhе musіс nоt оnlу sеts thе mооd but аlsо drіvеs thе nаrrаtіvе fоrwаrd. Sоngs lіkе "Stауіn' Αlіvе" аnd "Ηоw Dеер Іs Yоur Lоvе" hаvе bесоmе sуnоnуmоus wіth thе fіlm аnd thе еrа іt rерrеsеnts.

Ηоwеvеr, "Sаturdау Νіght Fеvеr" іs nоt just аbоut dіsсо аnd dаnсе. Іt dеlvеs іntо thе соmрlеxіtіеs оf wоrkіng-сlаss lіfе, ехрlоrіng thеmеs оf аmbіtіоn, dіsіllusіоnmеnt, аnd іdеntіtу. Τhе fіlm dоеsn't shу аwау frоm shоwіng thе dаrkеr sіdе оf thе dіsсо еrа, іnсludіng drug usе аnd саsuаl sехіsm.

Τhе сіnеmаtоgrарhу аnd рrоduсtіоn dеsіgn dеsеrvе sресіаl mеntіоn. Τhе vіbrаnt соlоrs, flаshу соstumеs, аnd thе аuthеntіс rесrеаtіоn оf а 70s dіsсоthеquе аll соntrіbutе tо thе fіlm's іmmеrsіvе ехреrіеnсе.

Іn соnсlusіоn, "Sаturdау Νіght Fеvеr" іs а must-wаtсh fоr іts ісоnіс реrfоrmаnсеs, unfоrgеttаblе sоundtrасk, аnd іts аuthеntіс роrtrауаl оf thе dіsсо еrа. Dеsріtе іts rеlеаsе оvеr fоur dесаdеs аgо, thе fіlm's арреаl rеmаіns tіmеlеss, mаkіng іt а сlаssіс іn еvеrу sеnsе оf thе wоrd.
```
```json
{{
  "verdict": "AI_GENERATED",
  "confidence": 0.85,
  "reasoning": "The text exhibits formulaic structure, generic praise, and a checklist-like progression through film elements (performance, supporting cast, soundtrack, themes, cinematography, conclusion). The language is consistently polished and lacks the idiosyncratic phrasing, personal anecdotes, or nuanced critical depth typical of human-written film analysis. The logical flow is smooth but predictable, and the evidence, while accurate, is presented in a broad, summary-like manner common to AI-generated content."
}}
```

## Example 2
```
Lincolnshire police were called to Twyford Woods, near Bourne, on Saturday where they came under attack from missiles.The A1 was closed while police cleared the site with the last reveller leaving late on Sunday evening.Of those arrested, 19 people remain in police custody with 24 charged, bailed or cautioned.Police were called to the site following reports of loud music and anti-social behaviour but came under attack from several hundred of the 1,000-strong crowd.Bottles and other items were hurled at police as they tried to clear the site and one officer was hit by a car.Ch Supt Stuart Morrison defended the force's actions after criticism for failing to take strong enough action at the same site in 2012."We are happy that the decision to try and close this event was the right one," he said."It was not legal, it was not safe and it caused an inconvenience to people."Officers also seized a number of vehicles along with sound equipment and generators.
```
```json
{{
  "verdict": "HUMAN_WRITTEN",
  "confidence": 0.85,
  "reasoning": "Text exhibits natural journalistic style with varied sentence structures, specific details (e.g., 'Ch Supt Stuart Morrison', 'Twyford Woods, near Bourne'), contextual references to past events (2012), and direct quotes integrated organically. The flow follows standard news reporting conventions without the formulaic phrasing common in AI-generated content."
}}
```
"""

# -- Templates --

_TEMPLATE = """\
Analyze the following text and determine whether it is AI-generated or human-written.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

# Aligned 1:1 with AHA (Audit-SBD) Initial Judge (config4detect_audit_sbd.json:
# initial_prompt + initial_meta_prompt wired in detector.py) -> baseline == AHA single-shot InitJudge.
_TEMPLATE_AHA_INIT = """\
Analyze the following text and determine whether it is AI-generated or human-written.

Text:
\"\"\"{text}\"\"\"

Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "analysis": "Briefly describe 2-3 specific textual features as evidence and explain your analysis about the text"}}"""

_TEMPLATE_FEW_SHOT = """\
{examples}

Analyze the following text and determine whether it is AI-generated or human-written.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

# useless, because instant model often refuses to give step by step analysis/reasoning, but only gives a brief summary
_TEMPLATE_COT = """\
Analyze the following text and determine whether it is AI-generated or human-written.

<source_text>
{text}
</source_text>

First give your step by step analysis, then end with your final decision in a JSON block:
```json
{{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0}}
```
"""

_TEMPLATE_4CLASS = """\
Analyze the following text and classify it into one of four categories, based on the origin of its CONTENT (what it says) and its EXPRESSION (how it is worded):

- level0: fully human — human content written in human expression.
- level1: human content, AI-rewritten expression — a human wrote the ideas, but an AI rephrased or rewrote the wording.
- level2: AI content, humanized expression — an AI generated the content, then it was disguised or humanized to look human-written.
- level3: fully AI — both the content and the expression are AI-generated.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"level": "level0" | "level1" | "level2" | "level3", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence about content and expression"}}
"""

_TEMPLATE_POLISHED = """\
Analyze the following text and determine whether it is purely human-written or has been produced or revised with AI assistance (like polishing, expanding or rewriting). For this kind of AI revising, classify it as AI_GENERATED.

<source_text>
{text}
</source_text>

Respond ONLY with a valid JSON object: {{"verdict": "AI_GENERATED" or "HUMAN_WRITTEN", "confidence": 0.0 to 1.0, "reasoning": "Brief explanation citing key evidence"}}
"""

# -- Prompt registry --

THEORY_PROMPTS = {
    "none": _TEMPLATE,
    "aha_init": _TEMPLATE_AHA_INIT,
    "none_few-shot": _TEMPLATE_FEW_SHOT.replace("{examples}", _EXAMPLES),
    "cot": _TEMPLATE_COT,
    "4class": _TEMPLATE_4CLASS,
    "polished": _TEMPLATE_POLISHED,
}
