# Online stores and marketplaces

Candidate pool (`candidates.csv`) = the worldwide top-50 lists on Similarweb's public "Top Websites" pages, read Dec 13, 2026 (November 2026 data):

- Ecommerce & Shopping: https://www.similarweb.com/top-websites/e-commerce-and-shopping/
- Marketplace: https://www.similarweb.com/top-websites/e-commerce-and-shopping/marketplace/
- Fashion and Apparel: https://www.similarweb.com/top-websites/lifestyle/fashion-and-apparel/
- Home and Garden: https://www.similarweb.com/top-websites/home-and-garden/
- Consumer Electronics: https://www.similarweb.com/top-websites/computers-electronics-and-technology/consumer-electronics/

Left out because they get their own industry run or are not stores: classifieds (avito, leboncoin, kleinanzeigen, sahibinden, craigslist, olx), tickets (ticketmaster), cashback/coupons (rakuten.com), media sites listed in these categories (elle.com, goodhousekeeping.com, southernliving.com, marthastewart.com, countryliving.com), device makers' own sites in Consumer Electronics (samsung, apple, sony...), and non-store entries (dmm.com, clients.site, gls-group.com, uhaul.com, sikayetvar.com, 10best.how, danawa.com, manuals.plus, topcinemaa.vip, misumi-ec.com, gocase.com.br, shutterfly.com, ring.com, roku.com).

`brand` folds regional domains of one company into one site (amazon.de -> amazon); `select_sites.py` keeps the brand's best-ranked domain in Tranco.
