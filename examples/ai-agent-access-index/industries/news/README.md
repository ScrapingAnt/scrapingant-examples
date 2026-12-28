# News sites

Candidate pool (`candidates.csv`), read Dec 28, 2026 (November 2026 data unless noted). All rankings are built on Similarweb traffic data:

- Similarweb worldwide top 50, News & Media Publishers: https://www.similarweb.com/top-websites/news-and-media/
- Press Gazette, top 50 news websites in the world in any language (May 2026 data): https://pressgazette.co.uk/media-audience-and-business-data/media_metrics/biggest-news-websites-2026/
- Press Gazette, top 50 English-language news websites in the world: https://pressgazette.co.uk/media-audience-and-business-data/media_metrics/most-popular-websites-news-world-monthly-2/
- Press Gazette, top 50 news websites in the US: https://pressgazette.co.uk/media-audience-and-business-data/media_metrics/most-popular-websites-news-us-monthly-3/
- Similarweb public top 5 News & Media Publishers in France, Mexico, Turkey and Japan (country lists show only the top 5 without an account)
- Press Gazette, top 25 UK news publishers by audience (Ipsos iris), news brands only, mapped to their main domain: https://pressgazette.co.uk/media-audience-and-business-data/media_metrics/most-popular-websites-news-uk-monthly-2/

Left out because they mainly aggregate or host other people's stories rather than run a newsroom: Yahoo (yahoo.com, yahoo.co.jp, news.yahoo.com, news.yahoo.co.jp, finance.yahoo.com), msn.com, news.google.com, news.naver.com, newsbreak.com, auone.jp, livedoor.jp, drudgereport.com, substack.com. Also left out: douyin.com (video app), fmkorea.com (community forum), sacnilk.com (box-office data), and non-news entries of the UK list (ITV and Channel 4, whose homepages are streaming services; Money Saving Expert; Good Food; Hello! Magazine).

`brand` folds domains of one company into one site (bbc.com and bbc.co.uk -> bbc; thesun.co.uk and the-sun.com -> thesun); `select_sites.py` keeps the brand's best-ranked domain in Tranco.
