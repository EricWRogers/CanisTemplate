# super-alpha-0016

This release updates Canis from `f0552de` to `cfab9b2` and keeps the starter scene and gameplay unchanged.

## Scene grid

- Opaque objects hide the ground grid behind them. The red and blue axes follow the same depth rules.
- Major and minor divisions stay fixed in world space when the camera moves. The smallest interval follows translation snapping.
- Fine lines fade as they crowd together in the distance. The grid fades toward the horizon instead of ending at a hard edge.
- The editor draws the grid in a single pass. The Scene toolbar still controls visibility, and gameplay cameras do not draw it.

## Getting started

In CanisPack, choose **New project**, refresh the template list, then select **super-alpha-0016**. Existing projects keep their pinned engine revision.

## Validation

The Linux editor was checked from two camera angles with the grid enabled and disabled. The serial test run passed 71 of 74 tests. All three failures also occurred with the previous engine build. The text test requires a missing Antonio font, the render optimization test reports a shadow cascade sampler mismatch, and the texture inspector test crashes under Xvfb.
