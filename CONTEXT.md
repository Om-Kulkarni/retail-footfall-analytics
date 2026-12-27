# Retail footfall analytics

Terms used to describe what people do in a shop, as seen by one fixed camera.

## Language

**Track**:
One ID followed by the tracker through a clip. One person can produce several tracks.
_Avoid_: Unique person, unique visitor

**Entry**:
A track fully crossing the entrance line's buffer inwards. Hovering on the line is not an entry.
_Avoid_: Visit, visitor

**Exit**:
A track fully crossing the entrance line's buffer outwards.

**Zone**:
A marked area of the floor where stopping is of interest, such as a counter or display.

**Visit**:
One stay by a track in a zone that lasts at least the minimum time. A brief absence does not end it.
_Avoid_: Entry

**Dwell time**:
How long a visit lasts, including brief absences.

**Cut-off visit**:
A visit already under way when the clip starts, or still under way when it ends. Its dwell time is known only as "at least" a value.
