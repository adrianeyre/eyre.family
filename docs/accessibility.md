# Accessibility

[Back to the README](../README.md)

The site is built to meet the
[Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/) at Level AA. The
statement for visitors is behind "Accessibility" in the footer. Nobody outside has audited it, and
automated tests cannot find every problem.

| Need                    | How it is met                                                                         |
| ----------------------- | ------------------------------------------------------------------------------------- |
| Contrast                | 4.5:1 for text and 3:1 for large text, in every theme and mode, over the picture too  |
| Keyboard                | Everything is a link, button or radio button, with a clear focus ring and a skip link |
| Focus not obscured      | Scrolling stops clear of the sticky footer, which stops being sticky on short screens |
| Target size             | Every control is at least 24 by 24 pixels                                             |
| Zoom and small screens  | The page fits 320 pixels across, and copes with wider text spacing                    |
| Motion                  | Movements are short and never repeat, and stop if the device asks for reduced motion  |
| Windows contrast themes | Buttons and the signpost keep their edges                                             |

## Keep in mind

- Text over the picture has to stay over the sky. If you move it, run the tests.
- A link that opens a new tab has to say so.
- Update the statement in `index.html`, and its date, when something it says changes.
