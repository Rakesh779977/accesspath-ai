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
- Browser geolocation can be explicitly enabled by the user and snapped to the nearest imported graph node within a bounded radius. This is approximate nearest-node snapping, not map matching; it may select the wrong side of a road or an inaccessible entrance.
- Browser text-to-speech can read the generated route description once. Continuous GPS tracking, off-route detection, indoor positioning and live turn-by-turn voice navigation are not implemented.
- The image model can miss barriers or hallucinate; its confidence score is not calibrated.
- Estimated time and route scoring are heuristic, not individualized safety assessments.

## Testing with participants

Run compensated, consent-based usability sessions with people who use different mobility aids and sensory navigation strategies. Provide a non-AI fallback, a way to report incorrect route information, and a clear explanation of the prototype's limitations. Never ask participants to traverse an unverified route as part of a test.


## Location and report review details

- Location permission is requested only after the user activates the location control. Coordinates are sent to the API for a nearest-node lookup and are not stored by this prototype.
- The nearest-node result is a graph-node approximation. It does not prove that the user can physically reach that node from their exact position.
- Spoken instructions are a one-time narration of the planned route. Users should not rely on them as a navigation safety system.
- The report review panel uses a shared operator API key. This is not user authentication or role-based access control and must not be exposed publicly without additional controls.
- A verified report can become outdated when a temporary obstruction is removed or conditions change. Operators need a freshness/revalidation process before verified reports can safely drive route decisions.
