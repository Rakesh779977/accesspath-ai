# Safety and accessibility principles

AccessPath is an assistive technology research prototype. It must not be represented as a certified mobility aid, emergency service or guarantee of safe passage.

## Non-negotiable principles

1. **Unknown is not accessible.** Missing map attributes must be represented as unknown, not converted into positive accessibility claims.
2. **No model-only routing.** LLM output cannot create route geometry or declare a segment safe.
3. **Human review for map changes.** Community reports remain pending until reviewed. High-impact changes require an accountable reviewer.
4. **Show uncertainty.** Display data provenance, last-verified time, confidence limitations and missing attributes.
5. **User control.** Users must be able to select mobility preferences and override them. Do not infer disability or persist sensitive mobility profiles unnecessarily.
6. **Privacy by default.** Avoid collecting names, home addresses or precise movement histories. Do not store uploaded photos in this starter.
7. **Co-design.** Involve wheelchair users, blind/low-vision users, people with temporary mobility limitations and accessibility specialists in design and evaluation.

## Current limitations

- Demo data is synthetic and must not be used to travel.
- The OSM importer reads tags but does not independently validate their correctness.
- No live GPS location, map matching, indoor positioning or turn-by-turn voice navigation is implemented yet.
- The image model can miss barriers or hallucinate; its confidence score is not calibrated.
- Estimated time and route scoring are heuristic, not individualized safety assessments.

## Testing with participants

Run compensated, consent-based usability sessions with people who use different mobility aids and sensory navigation strategies. Provide a non-AI fallback, a way to report incorrect route information, and a clear explanation of the prototype's limitations. Never ask participants to traverse an unverified route as part of a test.
