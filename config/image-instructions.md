## Ben Brenner Asks Stupid Questions — Image System Brief

**Visual Identity**
Each post uses a naturalist expedition field journal aesthetic — pen and ink on aged cream sketchbook paper with a single watercolor accent color that varies by post topic (indigo for political/philosophical, ochre for food/cultural, vermillion for scientific/physical). No text anywhere in any image. No photorealism.

**Image Architecture Per Post**
Every post generates one spread image and derives all section images from it via cropping. No separate section image generation.

**Generation Workflow**
1. Post outline and section headers are used to build a JSON spec defining each visual element, its subject description, its normalized position coordinates on the spread (0.0–1.0), render layer order, and wash placement
2. The base image is an empty aged sketchbook spread (already generated, saved as asset)
3. The JSON is submitted to Nano Banana Pro which composites all elements onto the base
4. The resulting high-resolution spread is the header image
5. A `crop_map` object in the JSON defines named crop regions — one per section — which are extracted programmatically to produce section illustrations

**Pipeline Integration**
The JSON spec is the handoff format between content/editorial (Claude generating the spec from the post outline) and image generation (Nano Banana executing it). The schema is post-agnostic and reusable across all topics.

**The proof of concept spread is already working** — the Machiavelli image is your visual template reference.