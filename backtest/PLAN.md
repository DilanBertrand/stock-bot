# Second test: other ways to choose stocks. Written before any result was seen
Six methods, each from published long-run research, with no settings to tune. Ranks run from 0 to 1 among the index members of that day.
1. strong: highest return over 12 months, leaving out the latest month.
2. calm: smallest weekly price swings over a year.
3. quality: average rank of return on assets and return on equity.
4. cheap: average rank of profit against price and of cash profit (EBITDA) against company value.
5. fair: quality at a fair price, the average rank of return on assets and of profit against price.
6. mix: average of strong, calm, quality and cheap.
Ten stocks, two per sector at most, renewed every six months. Each result is the average of six portfolios that start one month apart, so that the starting month doesn't decide it. Dividends in on both sides.
Choice: the method with the best yearly gain from 2011 to 2018, seen through its lead over the equal mix of all stocks divided by how much that lead varies (information ratio).
Pass mark, on 2019 to September 2026: it beats both the S&P 500 and the equal mix of the same stocks, it does so in 2019-2022 and in 2023-2026 separately, and its worst fall is at most 5 points deeper than the S&P 500's.
Known weakness: the later years are not fully unseen, because the first test already showed which kinds of stocks rose then.
Fees: $1.50 for every buy and sell, starting with $100, $1,000 and $10,000, against one purchase of an S&P 500 fund.

## Added on the same day, after the 2011-2018 comparison and before the later years were opened
Asked for: one score from several factors, news included. So the method under test is now the mix, not quality alone (which led in 2011-2018). Quality is still shown.
News is measured in two ways, both fixed here:
- reaction: how the price did against the S&P 500 from the close before the last earnings report to the close two trading days later. Reports older than 100 days don't count.
- headlines: good minus bad headlines divided by all headlines of the last 90 days, by the word lists in headlines.py. Fewer than five headlines don't count. The data ends in 2023.
mixnews = average of strong, calm, quality, cheap and news, where news is the average rank of the two measures that exist, or the middle when there is none.
Also shown: the mix with each news measure alone. Same pass mark. GDELT, the first idea for news tone, turned the requests away.
The headline counts come from the set's larger file alone (headlines2), because it already holds the smaller one's stories. Decided before the later years were opened.
