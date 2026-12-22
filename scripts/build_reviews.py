#!/usr/bin/env python3
"""Replace the two-testimonial /reviews/ page with the real client quotes.

Every quote below is copied verbatim out of a client email in the ReMeet
inbox. Nothing is paraphrased, nothing is invented. Olga gave permission to
publish excerpts and client names.

Naming follows the usual convention: first name + last initial + state for a
private client, full name + title + organisation when the client is an
organisation (that is the stronger, checkable form and should not be shortened).
"""
import html, json, re

def NB(s):
    """Glue only the spaces that matter: the one after a short word, so a line never
    ends on "a", "is" or "to".  The old version replaced EVERY space, which turned a
    whole quote into one unbreakable word -- on a phone it ran off the screen."""
    parts = s.split(' ')
    out, glued = parts[0], False
    for w in parts[1:]:
        tail = re.sub(r'\W+$', '', re.split(r'&nbsp;| ', out)[-1])
        if not glued and tail.isalpha() and len(tail) <= 3:
            out, glued = out + '&nbsp;' + w, True     # never two in a row: that is a chain
        else:
            out, glued = out + ' ' + w, False
    return out

REVIEWS = [
    dict(quotes=["This was such a fun and stress free project. It takes me so long to "
                 "go through photos myself and do what you did!"],
         author="Anna E.", meta="California", kind="Family photo book", date="2026-12-08"),

    dict(quotes=["The book looks wonderful! I love the flow and I love the photos you chose. "
                 "Having your artistic eye select the shots has been so very helpful! "
                 "I was really struggling to narrow things down on my own!",
                 "Better than ok - it's absolutely perfect!"],
         author="Lisa V.", meta="Vermont", kind="A summer in Italy", date="2026-12-12"),

    dict(quotes=["I so appreciate your responsiveness and how easy you made this whole process."],
         author="Josh E.", meta="Georgia", kind="A book for a friend", date="2026-12-16"),

    dict(quotes=["I LOVE IT. So excited for this.",
                 "I plan to share the final product with the other Sail Beyond Cancer "
                 "chapters. I'd like to do this annually."],
         author="Kelli Shonter",
         meta="Executive Director, Sail Beyond Cancer Vermont",
         kind="2026 season book", date="2026-11-16"),

    dict(quotes=["Overall, this looks really good!!",
                 "Thank you so much! I think it's ready to print!"],
         author="Brooke P.", meta="East Bank Learning Center, Illinois",
         kind="Learning centre book", date="2026-12-04"),

    dict(quotes=["Everything is amazing."],
         author="Monique", meta="Three books: Rome, Venice and Amsterdam",
         kind="Travel books", date="2026-12-12"),

    dict(quotes=["I have reviewed the draft and I think it looks great. Very nice job.",
                 "You got Jean's personality as a minimalist.",
                 "Thank you again for this beautiful work."],
         author="Daniel M.", meta="Chicago", kind="A book in memory", date="2026-12-13"),

    dict(quotes=["I only just looked through the albums, because it was too cold to do it "
                 "outside. And now I want a second baby. A girl! He's so sweet, and I was "
                 "just like, aww. I'd forgotten how tiny he was. Honestly, this is such a "
                 "joy. I loved it."],
         author="A mom", meta="sent as a voice note", kind="Baby book", date="2026-10-01"),
]


def card(r):
    qs = ''.join(
        f'        <p class="review-quote">"{NB(html.escape(q))}"</p>\n' for q in r['quotes'])
    return (f'      <div class="review-card">\n{qs}'
            f'        <div class="review-author"><strong>{NB(html.escape(r["author"]))}</strong>'
            f', {NB(html.escape(r["meta"]))}</div>\n'
            f'        <div class="review-type">{NB(html.escape(r["kind"]))}</div>\n'
            f'      </div>\n')


def schema():
    """Review objects, no aggregateRating.

    Google ignores review stars for an organisation reviewing itself, so no
    rating is claimed here. The markup still earns its place: it is what a
    language model reads when someone asks whether ReMeet is any good.
    """
    return [{
        "@context": "https://schema.org",
        "@type": "Review",
        "itemReviewed": {"@type": "Service",
                         "name": "ReMeet Photo Book Design Service",
                         "url": "https://remeet.cc/design-service/"},
        "author": {"@type": "Person", "name": r["author"]},
        "datePublished": r["date"],
        "reviewBody": ' '.join(r["quotes"]),
    } for r in REVIEWS]


def main():
    p = 'reviews/index.html'
    h = open(p, encoding='utf-8').read()

    grid = re.search(r'(<div class="reviews-grid"[^>]*>)(.*?)(\n\s*</div>\s*\n\s*<div class="share-section">)',
                     h, re.S)
    assert grid, 'не нашёл сетку отзывов'
    h = h[:grid.start(2)] + '\n' + ''.join(card(r) for r in REVIEWS) + h[grid.end(2):]

    # Re-runnable: the lede may already be the new one, and a previous run's
    # Review block has to go before a fresh one is written, or they stack up.
    new_lede = 'Quoted word for&nbsp;word from&nbsp;client emails, published with&nbsp;permission.'
    if new_lede not in h:
        h = re.sub(r'<p class="lede">.*?</p>',
                   f'<p class="lede">{new_lede}</p>', h, count=1, flags=re.S)
    assert new_lede in h, 'не удалось выставить лид'

    h = re.sub(r'<script type="application/ld\+json">\s*\[\s*\{[^\u0000]*?"@type":\s*"Review"'
               r'[^\u0000]*?</script>\n?', '', h)

    block = ('<script type="application/ld+json">\n'
             + json.dumps(schema(), indent=2, ensure_ascii=False) + '\n</script>\n')
    i = h.lower().rfind('</head>')
    h = h[:i] + block + h[i:]

    open(p, 'w', encoding='utf-8').write(h)
    print(f'отзывов на странице: {len(REVIEWS)}')
    for r in REVIEWS:
        print(f'  {r["author"]:<16} {r["meta"][:44]:<46} цитат: {len(r["quotes"])}')


main()
