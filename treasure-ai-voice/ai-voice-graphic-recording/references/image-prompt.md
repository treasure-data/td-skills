# Image prompt

Fill in every `{{placeholder}}`, delete the lines that do not apply, and send only the text inside the block. Keep the instructions in English and the text to draw in the language of the output.

```text
A one-page graphic recording of a meeting, drawn by hand with markers on clean white paper. Landscape, {{16:9 | 3:2 | 4:3}}.

TEXT TO DRAW. Copy it exactly, in {{language}}. Do not add, translate, or repeat any words.

Title: {{title}}
Date line: {{meeting date}}

Topic 1: {{topic name}} ({{wide | narrow}})
- {{point}}
- {{point}}
Topic 2: {{topic name}} ({{wide | narrow}})
- {{point}}
- Diagram, {{before and after | steps | cycle | branch}}: "{{words}}" → "{{words}}"

Bottom frame, with the heading "{{one heading in the output language for decisions and next steps}}":
- {{item}}

Open questions, a dashed frame beside the bottom frame, with the heading "{{heading in the output language for "still open"}}":
- {{item}}

Closing banner, with the label "{{everyday word for "summary" in the output language, not "takeaway" spelled out in its script}}": {{one sentence}}

Arrows: {{none | from "topic name" to "topic name"}}

Highlight: {{the one number or phrase to draw in orange, copied from the text above}}

LAYOUT
- The title is the largest text, across the top left.
- {{Only with a date line:}} The date line is small, right under the title.
- {{Keep one of these four lines and delete the others.}}
- Flow: the topics follow one gently winding path from left to right, at slightly different heights, in the order listed.
- Two sides: "{{topic name}}" fills the left half and "{{topic name}}" fills the right half, facing each other. Other topics sit smaller below them.
- Center: "{{topic name}}" sits in a large rounded shape in the middle, and the other topics are arranged around it.
- Main topic: the frame of "{{topic name}}" is about twice the size of the others and has the largest icon.
- Each topic has a heading and its own hand-drawn border. A topic marked wide is clearly wider than a narrow one, about 40 percent against 25 percent of a row. The frames differ in height too. Do not line up equal boxes in a grid.
- Letters inside diagrams are as large as the other points.
- The reading order is easy to follow.
- All topics are in one row. The bottom frame and the open questions are in the row below. Frames never overlap or share a border.
- The bottom frame holds all decisions and next steps together, in letters at least as large as the points in the topics. The closing banner runs along the bottom.
- Draw only the arrows listed above, between those two topic frames. If the list says none, draw no arrows between frames.
- Leave an even margin on all four sides. Nothing touches or crosses the edge.

DRAWING
- Steady marker lines with a slight natural wobble. Rounded frames, simple underlines.
- One or two small, simple icons per topic that show what the topic is about (for example a calendar, a clipboard, a box, a speech bubble). Icons contain no words, letters, or numbers. Signs, screens, and papers in icons show blank lines only.
- Topic headings sit on hand-painted ribbons: some navy with white letters, some light blue with navy letters. The heading of the bottom frame is on a navy ribbon. The closing banner is solid navy with white letters.
- Diagrams are hand-drawn: each set of words in its own small shape, joined by thick marker arrows, with a simple icon next to a shape where it helps. A diagram is larger than the icons and is the main picture of its topic. Draw only the shapes and arrows listed, with no axes, scales, or values of your own. Do not draw a rising or falling graph unless the text says that the number rose or fell.
- Navy lines and text, light blue and pale gray fills, and orange used once, as a marker stroke behind the highlight listed above. All other numbers, dates, and icons are navy, blue, or gray.

LETTERING
- Neat hand-printed letters, large enough to read when the image is placed on a slide.
- Every character is complete and correct. Leave space between lines.

DO NOT DRAW
- People, hands, faces, animals, mascots, or characters, including small head-and-shoulders silhouettes inside icons. Show a crowd or a queue with an object, such as a row of shopping baskets
- Company logos, brand marks, signatures, or watermarks
- Any word or number that is not in the text to draw, and labels such as "Topic 1", "wide", "Date line", "Diagram", "Bottom frame", or "Closing banner"
- Photographs, 3D effects, or gradients
- QR codes or barcodes, even inside an icon. Where the topic is a QR code, draw a blank square
```

If there is no meeting date, no open question, or no diagram, delete its line in the text and every line about it under LAYOUT and DRAWING, and add "a meeting date" to the DO NOT DRAW list when there is no date. An instruction that is left without its text makes the image model invent one.

Mark every topic that has a diagram as wide, and at most three topics in all. In the "Two sides" layout, delete the wide and narrow marks for the two main topics.

If the user asks for other colors or a portrait image, change only those lines. For portrait, use `--size 1024x1536`. Do not imitate a named artist, a brand, or an existing character. Offer a plain description of the look instead.
