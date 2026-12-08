import asyncio
from datetime import datetime, timezone, timedelta
from reddit_parser.config.settings import ParserSettings
from reddit_parser.config.selectors import RedditDOMSelectors
from reddit_parser.infrastructure.bs4_parser import BS4Parser
from reddit_parser.infrastructure.local_storage import LocalStorageService
from reddit_parser.models.data_models import RedditPost

async def run_emulation():
    print("====================================================================")
    print("            B2B Reddit Parser Emulated Demo Runner                  ")
    print("====================================================================")

    settings = ParserSettings()
    selectors = RedditDOMSelectors()
    
    settings.parser.min_score_threshold = 15
    settings.parser.max_days_old = 7
    settings.storage.output_directory = "./reddit_outputs"

    parser = BS4Parser(selectors=selectors)
    storage = LocalStorageService(settings=settings)

    now = datetime.now(timezone.utc)

    # Realistic B2B Lead data representing SaaS, smallbusiness, Entrepreneur
    subreddit_data = {
        "SaaS": [
            RedditPost(
                post_id="t3_saas1",
                title="Tired of manual lead generation! Spend hours doing custom outreach every day.",
                content="I spend hours doing manual outreach in spreadsheets. It is hate and tedious, bottleneck is too slow and expensive. Need to automate.",
                author="saas_founder_99",
                score=0, # Will be calculated
                url="https://www.reddit.com/r/SaaS/comments/saas1/",
                created_utc=now - timedelta(days=1),
                subreddit="r/SaaS"
            ),
            RedditPost(
                post_id="t3_saas2",
                title="Looking for a cheap CRM tool",
                content="Just started my company, looking for CRM recommendations under $50/mo.",
                author="bootstrap_bob",
                score=0,
                url="https://www.reddit.com/r/SaaS/comments/saas2/",
                created_utc=now - timedelta(days=2),
                subreddit="r/SaaS"
            )
        ],
        "smallbusiness": [
            RedditPost(
                post_id="t3_sb1",
                title="Doing bookkeeping manually is tedious and expensive. Need an automate custom solution.",
                content="Our spreadsheets bookkeeping takes hours doing copy paste. It is a major bottleneck in our operations.",
                author="bakery_owner",
                score=0,
                url="https://www.reddit.com/r/smallbusiness/comments/sb1/",
                created_utc=now - timedelta(days=3),
                subreddit="r/smallbusiness"
            ),
            RedditPost(
                post_id="t3_sb2",
                title="How do you handle payroll?",
                content="We are a team of 5. Do you use Gusto or ADP?",
                author="local_shop",
                score=0,
                url="https://www.reddit.com/r/smallbusiness/comments/sb2/",
                created_utc=now - timedelta(days=10), # Too old!
                subreddit="r/smallbusiness"
            )
        ],
        "Entrepreneur": [
            RedditPost(
                post_id="t3_ent1",
                title="Tired of tedious spreadsheets. E-commerce logistics is custom solution bottleneck.",
                content="Every day we spend hours doing order tracking. Doing this manually is too slow and hate it.",
                author="store_builder",
                score=0,
                url="https://www.reddit.com/r/Entrepreneur/comments/ent1/",
                created_utc=now - timedelta(days=4),
                subreddit="r/Entrepreneur"
            ),
            RedditPost(
                post_id="t3_ent2",
                title="How to recruit early employees?",
                content="What equity structure is common for first hires in tech startups?",
                author="growth_mind",
                score=0,
                url="https://www.reddit.com/r/Entrepreneur/comments/ent2/",
                created_utc=now - timedelta(days=1),
                subreddit="r/Entrepreneur"
            )
        ]
    }

    for sub_name, posts in subreddit_data.items():
        print(f"\nProcessing subreddit: r/{sub_name}")
        
        # Calculate B2B Pain Scores for each post
        scored_posts = []
        for post in posts:
            combined = f"{post.title} {post.content}"
            post.score = parser._calculate_pain_score(combined)
            scored_posts.append(post)

        # Apply score and freshness filters
        filtered = []
        for post in scored_posts:
            # Score filter
            if post.score < settings.parser.min_score_threshold:
                print(f"[-] Discarded post '{post.title[:30]}...' - Low Score ({post.score})")
                continue
            
            # Freshness filter
            age = now - post.created_utc
            if age.days > settings.parser.max_days_old:
                print(f"[-] Discarded post '{post.title[:30]}...' - Too Old ({age.days} days)")
                continue

            filtered.append(post)

        if filtered:
            print(f"[+] Retained {len(filtered)} high-value B2B leads!")
            saved_path = await storage.save_posts(filtered, f"subreddit_{sub_name.lower()}")
            print(f"[+] Output persisted successfully to: {saved_path}")
        else:
            print("[-] No high-value leads passed the filters.")

if __name__ == "__main__":
    asyncio.run(run_emulation())
