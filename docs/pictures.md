# Pictures

[Back to the README](../README.md)

The countryside is a 3D model, written in Python in `art/scene.py` and rendered with
[Blender](https://www.blender.org) 5.3. There are four pictures: day and evening, each in landscape
at 6000 by 2730 pixels and in portrait at 1800 by 3600. Each has a close-up of the cottage too, from
the same camera but much sharper, which lies exactly over it. The browser downloads one picture and
its close-up, in sizes that suit the screen. The landscape is wider than most screens, so that they
crop its sides and not the
lane and the sheep along its foot. Both shapes show more than the page ends on, because it opens on
the whole view and moves in until only the close-up shows.

The places of the cottage and the close-up in each picture are in `.view`, in `src/style.css`. If you
move either in `art/scene.py`, change them there too.

The files the site serves are in the repository, so you need this only to change them.

## Change the scene

Try things out small. The last two numbers are the size, as a percentage, and the quality:

```sh
blender -b -P art/scene.py -- day landscape /tmp/try.png 30 32
```

Near the top of the script are the places of the house and the lane (`HOUSE` and `ROAD_POINTS`). The
flock, trees and walls are further down, and the light and the camera are at the end.

## Render the finished pictures

Each takes about two minutes on a fast Mac.

```sh
for time in day evening; do for shape in landscape portrait landscape-close portrait-close; do
  blender -b --python-exit-code 1 -P art/scene.py -- $time $shape /tmp/renders/$time-$shape.png 100 160
done; done
node art/images.ts /tmp/renders
```

`art/images.ts` makes every size, and the icons. With no folder, it makes only the icons.

## Screenshots

The picture for link previews and the screenshots in the README are photographs of the page. Take
them again when it changes:

```sh
pnpm run build
pnpm run preview          # leave this running
node art/screenshots.ts   # in another terminal
```

Sites keep a copy of the link preview. When it changes, raise the number after `share.jpg?v=` in
`index.html`, so that they fetch the new one.
