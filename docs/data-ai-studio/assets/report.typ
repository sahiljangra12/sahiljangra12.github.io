// Data AI Studio report template (Typst). Used by assets/report.js; the generated main.typ imports it.
// A LaTeX-style article: New Computer Modern, numbered sections, booktabs tables, captioned figures and tables.

#let accent = rgb("#1f3b73")
#let muted = luma(95)

// a table in the booktabs style: a heavy rule above and below, a light one under the header, no vertical lines
#let btable(columns: (), align-cols: (), header: (), rows: (), size: 9pt) = {
  set text(size: size)
  let n = header.len()
  table(
    columns: if type(columns) == int { columns } else if columns.len() > 0 { columns } else { n },
    align: (x, y) => if align-cols.len() > x { align-cols.at(x) } else { left },
    stroke: none,
    inset: (x: 5pt, y: 3.4pt),
    table.hline(stroke: 0.9pt),
    table.header(..header.map(h => text(weight: "bold", h))),
    table.hline(stroke: 0.5pt),
    ..rows.flatten(),
    table.hline(stroke: 0.9pt),
  )
}

#let note(body) = block(width: 100%, inset: (x: 10pt, y: 8pt), radius: 2pt, fill: luma(246), stroke: (left: 2pt + accent), text(size: 9.5pt, body))

#let report(
  title: "Report",
  subtitle: none,
  authors: (),
  affiliation: none,
  date: none,
  abstract: none,
  keywords: (),
  short-title: none,
  brand: "Data AI Studio",
  paper: "us-letter",
  logo: none,
  body,
) = {
  set document(title: title, author: authors)
  set page(
    paper: paper,
    margin: (x: 1in, top: 1in, bottom: 1in),
    header: context {
      if counter(page).get().first() > 1 {
        set text(size: 8.5pt, fill: muted)
        grid(columns: (1fr, auto), smallcaps(if short-title != none { short-title } else { title }), brand)
        v(-6pt)
        line(length: 100%, stroke: 0.4pt + luma(170))
      }
    },
    footer: context {
      set text(size: 9pt, fill: muted)
      align(center, counter(page).display("1"))
    },
  )
  set text(font: "New Computer Modern", size: 10.5pt, lang: "en")
  set par(justify: true, leading: 0.62em, spacing: 1.05em)
  show math.equation: set text(font: "New Computer Modern Math")
  show raw: set text(font: "DejaVu Sans Mono", size: 8.2pt)
  show raw.where(block: true): it => block(width: 100%, fill: luma(247), inset: 8pt, radius: 2pt, stroke: 0.4pt + luma(215), it)
  show link: it => text(fill: accent, it)

  set heading(numbering: "1.1")
  show heading.where(level: 1): it => { v(1.1em, weak: true); text(size: 13.5pt, weight: "bold", it); v(0.55em) }
  show heading.where(level: 2): it => { v(0.9em, weak: true); text(size: 11.2pt, weight: "bold", it); v(0.4em) }
  show heading.where(level: 3): it => { v(0.7em, weak: true); text(size: 10.5pt, weight: "bold", style: "italic", it); v(0.3em) }

  set figure(gap: 8pt)
  show figure.where(kind: table): set figure.caption(position: top)
  show figure.caption: it => {
    set text(size: 9.2pt)
    set par(justify: false)
    block(width: 100%, [#text(weight: "bold", [#it.supplement #context it.counter.display(it.numbering).]) #it.body])
  }
  set table(gutter: 0pt)

  // ---- title block ----
  if logo != none { align(right, image(logo, height: 26pt)); v(-14pt) }
  v(10pt)
  align(center, {
    text(size: 19pt, weight: "bold", title)
    if subtitle != none { v(2pt); text(size: 12pt, fill: muted, subtitle) }
    v(12pt)
    if authors.len() > 0 { text(size: 11.5pt, authors.join(", ")); linebreak() }
    if affiliation != none { text(size: 10pt, style: "italic", affiliation); linebreak() }
    if date != none { v(2pt); text(size: 10pt, fill: muted, date) }
  })
  if abstract != none {
    v(14pt)
    pad(x: 0.45in, {
      align(center, text(size: 10pt, weight: "bold", smallcaps("Abstract")))
      v(2pt)
      set text(size: 9.6pt)
      abstract
      if keywords.len() > 0 { v(4pt); [*Keywords:* #keywords.join(", ")] }
    })
  }
  v(14pt)
  body
}
