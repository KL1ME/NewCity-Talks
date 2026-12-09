# City Talks — website

Στατικό site (Bold Editorial). Αρχική: `index.html`. Κοινό stylesheet: `assets/site.css`.
Έτοιμο για GitHub Pages (περιέχει `.nojekyll`).

## Εργαλεία (tools/)

Μετά από νέα σελίδα, άρθρο ή εικόνα:

```bash
python3 -m pip install pillow   # μία φορά
python3 tools/images.py         # WebP εκδόσεις, lazy loading, διαστάσεις εικόνων
python3 tools/seo.py            # meta/Open Graph/JSON-LD, sitemap.xml, feed.xml, robots.txt
```

Αν το site μεταφερθεί σε άλλο domain: `SITE_URL=https://city-talks.gr/ python3 tools/seo.py`.
