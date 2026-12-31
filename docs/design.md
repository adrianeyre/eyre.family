# Design

[Back to the README](../README.md)

The page follows the framing, craft and motion rules of
[stageshow](https://github.com/benjitaylor/skills), a skill for product illustrations. Its rules are
used here, not its code: its kit draws pretend apps, and this page has none.

## Layout

- **One picture, two things to read.** The title sits on open sky and the signpost stands in the
  field. The cottage is what the path leads to.
- **One block of colour.** The signpost carries the theme's colour, with the settings button to match.
  The footer is plain, so that it does not compete.
- **Nothing important is covered.** The signpost stands low and to the left, clear of the path and most of the sheep. Settings
  open under their button, with a light shade, so you can see the picture change.
- **Edges line up.** In a window, the title, words, cross and button share the same margins.
- **Icons come from one set,** [Phosphor](https://phosphoricons.com), in one weight. The GitHub mark is
  GitHub's own.

## Motion

Every movement has a cause, happens once and stops.

| When                  | What moves                                                                      |
| --------------------- | ------------------------------------------------------------------------------- |
| The page opens        | The view moves slowly in, for five seconds, and leaves the cottage on the right |
| The page opens        | The post rises from the grass, and its arms swing round to point the way        |
| A window opens        | It comes from what opened it: up from the footer, or down from the button       |
| A window closes       | It goes back the way it came, faster                                            |
| The mode changes      | Day fades into evening                                                          |
| The theme changes     | The colours fade across, quickly                                                |
| Pointing at the signs | That arm lifts a little                                                         |

The zoom stops at five seconds, as WCAG asks for a pause button on anything longer. The title and
picture are there from the first moment, so nobody waits to read. Things that arrive
use the `--arrive` curve and things that change position use `--travel`, both at the top of
`src/style.css`. With reduced motion, everything is simply in its place.
