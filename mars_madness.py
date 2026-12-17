import time
from mastodon import Mastodon
from mastodon.errors import MastodonBadGatewayError, MastodonInternalServerError, MastodonServiceUnavailableError
from dotenv import load_dotenv
import os
import random
import re
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance, ImageChops, ImageColor
import logging
from pathlib import Path
from enum import Enum
from color_schemes import THEMES

DEBUG_MODE = False
MOCK_DAY_IDX = 0
current_day_idx = MOCK_DAY_IDX

class BracketState(Enum):
    INTRO = 1
    CHARTQ1 = 2
    MATCHQ1 = 3    
    POLL_Q1 = 4
    CHARTQ2 = 5
    MATCHQ2 = 6
    POLL_Q2 = 7
    CHARTQ3 = 8
    MATCHQ3 = 9
    POLL_Q3 = 10
    CHARTQ4 = 11
    MATCHQ4 = 12
    POLL_Q4 = 13
    CHARTS1 = 14
    MATCHS1 = 15
    POLL_S1 = 16
    CHARTS2 = 17
    MATCHS2 = 18
    POLL_S2 = 19
    CHARTFI = 20
    MATCHFI = 21
    POLL_FI = 22
    WRAP_UP = 23

# Automatically detect the directory where mars_madness.py is actually stored
SCRIPT_DIR = Path(__file__).parent.resolve()

# Force all file targets to use exact, absolute paths
ENV_FILE = SCRIPT_DIR / ".env"
STATE_FILE = SCRIPT_DIR / "bracket_state.json"
GRAPHIC_FILE = SCRIPT_DIR / "bracket.png"
LOG_FILE = SCRIPT_DIR / "logs" / "mars_madness_errors.log"
# Force macOS to create the "logs" folder if it isn't there already
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
MOVIE_LIST_FILE = SCRIPT_DIR / "mars_madness_movie_list.json"

# Explicitly load the .env file from its exact absolute path
load_dotenv(dotenv_path=ENV_FILE)

# Update your logging setup to point to the exact log file path
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.ERROR,
    format="%(asctime)s - %(levelname)s - %(message)s",
)


# Only initialize Mastodon if we are in production mode
if DEBUG_MODE:
    mastodon = None
    print(
        f"🤖 RUNNING IN DEBUG MODE: Simulating Day Index {current_day_idx} (No live API calls)"
    )
else:
    current_day_idx = datetime.now().weekday()
    load_dotenv()
    mastodon = Mastodon(
        client_id=os.getenv("client_key"),
        client_secret=os.getenv("client_secret"),
        access_token=os.getenv("access_token"),
        api_base_url="https://mastodon.social",
    )



# in case mars_madness_movie_list.json doesn't load
FALLBACK_MOVIE_LIST = [
    "Earth vs. the Spider (1958)",
    "Zarkorr! the Invader (1996)",
    "End of the World (1977)",
    "In the Year 2889 (1969)",
    "Class of 1999 (1990)",
    "Seedpeople (1992)",
    "Terror in the Wax Museum (1973)",
    "Invasion: UFO (1980)",
    "Reptilian (1999)",
    "Silver Bullet (1985)",
    "Hercules in New York (1970)",
    "Communion (1989)",
    "Son of Dracula (1943)",
    "The Monster That Challenged The World (1957)",
    "Critters 4 (1992)",
    "The Golden Voyage of Sinbad (1973)",
    "Jason and the Argonauts (1963)",
    "The Adventures of Hercules (1985)",
    "Hercules (1983)",
]

MOVIE_LIST_PATH_ENV = os.getenv("MOVIE_LIST_PATH")

EMOJIS = ["🚨", "🧟", "👾", "👺", "☢️", "💀", "🦇", "🏚️", "🧪", "🎥", "🔥", "🎬", "🎞️", "🍿", "🧛", "🛸", "🤢", "🩸", "😱", "👻", "👽", "🎃", "👹"]

# Attempt to load from the external JSON file safely
if MOVIE_LIST_PATH_ENV:
    MOVIE_LIST_FILE = Path(MOVIE_LIST_PATH_ENV)
else:
    # Fail-safe local backup anchor changed to .txt
    MOVIE_LIST_FILE = SCRIPT_DIR / "mars_madness_movie_list.txt"

# Attempt to load from the external iCloud TXT file safely
if MOVIE_LIST_FILE.exists():
    for attempt in range(1, 4):
        try:
            with open(MOVIE_LIST_FILE, mode="r", encoding="utf-8") as f:
                movieList = json.load(f)
            print("☁️ Successfully loaded movie list from text configuration file.")
            break  # Success! Exit the retry loop.
        except (OSError, IOError) as lock_err:
            # Check specifically for Errno 11 (Resource deadlock avoided) or related OS locking errors
            if getattr(lock_err, "errno", None) == 11 or "deadlock" in str(lock_err).lower():
                logging.warning(
                    f"⚠️ File deadlock encountered on {MOVIE_LIST_FILE.name} (Attempt {attempt}/3): {lock_err}. Retrying in 10s..."
                )
                print(f"⚠️ Movie list file deadlocked (Attempt {attempt}/3). Retrying in 10 seconds...")
            else:
                logging.warning(
                    f"⚠️ I/O Error reading {MOVIE_LIST_FILE.name} (Attempt {attempt}/3): {lock_err}. Retrying in 10s..."
                )
                print(f"⚠️ Read error on movie list file (Attempt {attempt}/3). Retrying in 10 seconds...")
            
            time.sleep(10)
        except Exception as parse_err:
            logging.error(f"Fatal JSON parsing error in {MOVIE_LIST_FILE.name}: {parse_err}", exc_info=True)
            break  # Break immediately on bad JSON structure so we don't delay execution
    else:
        logging.error(
            f"Failed to parse movie list text file after 3 deadlock/lock retries. Falling back to default list."
        )
        movieList = FALLBACK_MOVIE_LIST

# movieList = [
#     {
#         "title": "Zarkorr! the Invader (1996)",
#         "image": "posters/zarkorr_the_invader_1996.jpg"
#     },
#     {
#         "title": "End of the World (1977)",
#         "image": "posters/end_of_the_world_1977.jpg"
#     },
#     {
#         "title": "In the Year 2889 (1969)",
#         "image": "posters/in_the_year_2889_1969.jpg"
#     },
#     {
#         "title": "Class of 1999 (1990)",
#         "image": "posters/class_of_1999_1990.jpg"
#     },
#     {
#         "title": "Seedpeople (1992)",
#         "image": "posters/seedpeople_1992.jpg"
#     },
#     {
#         "title": "Terror in the Wax Museum (1973)",
#         "image": "posters/terror_in_the_wax_museum_1973.jpg"
#     },
#     {
#         "title": "Invasion: UFO (1980)",
#         "image": "posters/invasion_ufo_1980.jpg"
#     },
#     {
#         "title": "Reptilian (1999)",
#         "image": "posters/reptilian_1999.jpg"
#     }
# ]

movieCriteria = [
    ["feels the ", "MOST", "LEAST", " likely to pass the Bechdel test"],
    ["feels the ", "MOST", "LEAST", " like a cash grab"],
    ["feels the ", "MOST", "LEAST", " like a ripoff of a better film"],
    ["feels the ", "MOST", "LEAST", " made-for-tv"],
    ["feels the ", "MOST", "LEAST", " outdated"],
    ["had the ", "MOST", "LEAST", " wasted potential"],
    ["has the ", "BIGGEST", "SMALLEST", " baddie"],
    ["has the ", "MOST EXPENSIVE", "CHEAPEST", " looking sets"],
    ["has the ", "MOST", "FEWEST", " deaths"],
    ["has the ", "MOST", "FEWEST", " famous actors"],
    ["has the ", "MOST", "FEWEST", " frogs"],
    ["has the ", "MOST", "FEWEST", " little guys"],
    ["has the ", "MOST", "FEWEST", " vegetarians"],
    ["has the ", "MOST", "LEAST", " B.D.E."],
    ["has the ", "MOST", "LEAST", " big dinosaur energy"],
    ["has the ", "MOST", "LEAST", " 'David Bowie' energy"],
    ["has the ", "MOST", "LEAST", " 'Vincent Price' energy"],
    ["has the ", "MOST", "LEAST", " 'castle' energy"],
    ["has the ", "MOST", "LEAST", " 'industrial' energy"],
    ["has the ", "MOST", "LEAST", " action"],
    ["has the ", "MOST", "LEAST", " amount of effort"],
    ["has the ", "MOST", "LEAST", " blood"],
    ["has the ", "MOST", "LEAST", " cheese"],
    ["has the ", "MOST", "LEAST", " coffee served"],
    ["has the ", "MOST", "LEAST", " competent hero"],
    ["has the ", "MOST", "LEAST", " consistent monster size"],
    ["has the ", "MOST", "LEAST", " conventional weapon"],
    ["has the ", "MOST", "LEAST", " convincing-looking monster"],
    ["has the ", "MOST", "LEAST", " dangerous monster"],
    ["has the ", "MOST", "LEAST", " destruction"],
    ["has the ", "MOST", "LEAST", " effective military or police"],
    ["has the ", "MOST", "LEAST", " fur"],
    ["has the ", "MOST", "LEAST", " growth"],
    ["has the ", "MOST", "LEAST", " monster screen time"],
    ["has the ", "MOST", "LEAST", " 'bird' energy"],
    ["has the ", "MOST", "LEAST", " 'bug' energy"],
    ["has the ", "MOST", "LEAST", " 'college' energy"],
    ["has the ", "MOST", "LEAST", " 'colonial' energy"],
    ["has the ", "MOST", "LEAST", " 'dad' energy"],
    ["has the ", "MOST", "LEAST", " 'Damsel in Distress' energy"],
    ["has the ", "MOST", "LEAST", " 'dragon' energy"],
    ["has the ", "MOST", "LEAST", " 'Earth' energy"],
    ["has the ", "MOST", "LEAST", " 'Florida' energy"],
    ["has the ", "MOST", "LEAST", " 'fish' energy"],
    ["has the ", "MOST", "LEAST", " 'flying' energy"],
    ["has the ", "MOST", "LEAST", " 'horse girl' energy "],
    ["has the ", "MOST", "LEAST", " 'Mad Scientist' energy"],
    ["has the ", "MOST", "LEAST", " 'plant' energy"],
    ["has the ", "MOST", "LEAST", " 'psychic' energy"],
    ["has the ", "MOST", "LEAST", " 'reptile' energy"],
    ["has the ", "MOST", "LEAST", " 'soccer mom' energy"],
    ["has the ", "MOST", "LEAST", " 'water' energy"],
    ["has the ", "MOST", "LEAST", " 'wind' energy"],
    ["has the ", "MOST", "LEAST", " abrupt ending"],
    ["has the ", "MOST", "LEAST", " aggressive Male Gaze"],
    ["has the ", "MOST", "LEAST", " annoying dialogue"],
    ["has the ", "MOST", "LEAST", " awkwardly-moving monster"],
    ["has the ", "MOST", "LEAST", " beach vibes"],
    ["has the ", "MOST", "LEAST", " boring filler scenes"],
    ["has the ", "MOST", "LEAST", " cartoonish-looking monster"],
    ["has the ", "MOST", "LEAST", " chewed scenery"],
    ["has the ", "MOST", "LEAST", " confusing geography"],
    ["has the ", "MOST", "LEAST", " confusing monster rules"],
    ["has the ", "MOST", "LEAST", " confusing plot"],
    ["has the ", "MOST", "LEAST", " crashes"],
    ["has the ", "MOST", "LEAST", " fake rocks"],
    ["has the ", "MOST", "LEAST", " fighting"],
    ["has the ", "MOST", "LEAST", " fire"],
    ["has the ", "MOST", "LEAST", " growth"],
    ["has the ", "MOST", "LEAST", " heart"],
    ["has the ", "MOST", "LEAST", " main character energy"],
    ["has the ", "MOST", "LEAST", " main character plot armor"],
    ["has the ", "MOST", "LEAST", " NASCAR energy"],
    ["has the ", "MOST", "LEAST", " nonsensical science"],
    ["has the ", "MOST", "LEAST", " plot holes"],
    ["has the ", "MOST", "LEAST", " rizz"],
    ["has the ", "MOST", "LEAST", " sandals"],
    ["has the ", "MOST", "LEAST", " toxic masculinity"],
    ["has the ", "MOST", "LEAST", " toxic vibe"],
    ["has the ", "MOST", "LEAST", " unnecessary scenes"],
    ["has the ", "MOST", "LEAST", " unnecessary slow-motion"],
    ["has the ", "MOST", "LEAST", " wood"],
    ["has the ", "FASTEST", "SLOWEST", " monster"],
    ["has the ", "BIGGEST", "SMALLEST", " baddie"],
    ["has the ", "STURDIEST", "FLIMSIEST", " looking sets"],
    ["has the ", "BEST", "WORST", " acting"],
    ["has the ", "BEST", "WORST", " characters"],
    ["has the ", "BEST", "WORST", " cinematography"],
    ["has the ", "BEST", "WORST", " costume and production design"],
    ["has the ", "BEST", "WORST", " ending"],
    ["has the ", "BEST", "WORST", " hero"],
    ["has the ", "BEST", "WORST", " monster/creature design"],
    ["has the ", "BEST", "WORST", " music and sound design"],
    ["has the ", "BEST", "WORST", " night scenes"],
    ["has the ", "BEST", "WORST", " plot twist"],
    ["has the ", "BEST", "WORST", " smell"],
    ["has the ", "BEST", "WORST", " story/script"],
    ["has the ", "BEST", "WORST", " tech"],
    ["has the ", "BEST", "WORST", " title"],
    ["has the ", "BEST", "WORST", " visual effects/CGI"],
    ["has the ", "BEST", "WORST", " weapons"],
    ["is the ", "BIGGEST", "SMALLEST", " disaster"],
    ["is the ", "MOST", "LEAST", " beefy"],
    ["is the ", "MOST", "LEAST", " chill"],
    ["is the ", "MOST", "LEAST", " complex"],
    ["is the ", "MOST", "LEAST", " cozy"],
    ["is the ", "MOST", "LEAST", " dark"],
    ["is the ", "MOST", "LEAST", " David Lynch-esque"],
    ["is the ", "MOST", "LEAST", " Devil Girl From Mars-esque"],
    ["is the ", "MOST", "LEAST", " Dracula-esque"],
    ["is the ", "MOST", "LEAST", " dramatic"],
    ["is the ", "MOST", "LEAST", " epic"],
    ["is the ", "MOST", "LEAST", " erotic"],
    ["is the ", "MOST", "LEAST", " experimental"],
    ["is the ", "MOST", "LEAST", " Frankenstein-esque"],
    ["is the ", "MOST", "LEAST", " fun"],
    ["is the ", "MOST", "LEAST", " funky"],
    ["is the ", "MOST", "LEAST", " funny"],
    ["is the ", "MOST", "LEAST", " Godzilla-esque"],
    ["is the ", "MOST", "LEAST", " interesting"],
    ["is the ", "MOST", "LEAST", " kaiju-esque"],
    ["is the ", "MOST", "LEAST", " likely to become a cult classic"],
    ["is the ", "MOST", "LEAST", " memorable"],
    ["is the ", "MOST", "LEAST", " original"],
    ["is the ", "MOST", "LEAST", " patriotic"],
    ["is the ", "MOST", "LEAST", " powerful"],
    ["is the ", "MOST", "LEAST", " professional"],
    ["is the ", "MOST", "LEAST", " raucous"],
    ["is the ", "MOST", "LEAST", " rewatchable"],
    ["is the ", "MOST", "LEAST", " Roger Corman-esque"],
    ["is the ", "MOST", "LEAST", " scary"],
    ["is the ", "MOST", "LEAST", " serious"],
    ["is the ", "MOST", "LEAST", " Star Trek-esque"],
    ["is the ", "MOST", "LEAST", " Star Wars-esque"],
    ["is the ", "MOST", "LEAST", " thought-provoking"],
    ["is the ", "MOST", "LEAST", " Titanic-esque"],
    ["is the ", "MOST", "LEAST", " Twilight Zone-esque"],
    ["is the ", "MOST", "LEAST", " violent"],
    ["is the ", "MOST", "LEAST", " acidic"],
    ["is the ", "MOST", "LEAST", " adult"],
    ["is the ", "MOST", "LEAST", " American"],
    ["is the ", "MOST", "LEAST", " angsty"],
    ["is the ", "MOST", "LEAST", " annoying"],
    ["is the ", "MOST", "LEAST", " athletic"],
    ["is the ", "MOST", "LEAST", " camp"],
    ["is the ", "MOST", "LEAST", " cat-like"],
    ["is the ", "MOST", "LEAST", " cheap"],
    ["is the ", "MOST", "LEAST", " cheesy"],
    ["is the ", "MOST", "LEAST", " childish"],
    ["is the ", "MOST", "LEAST", " conservative"],
    ["is the ", "MOST", "LEAST", " cringe"],
    ["is the ", "MOST", "LEAST", " cryptic"],
    ["is the ", "MOST", "LEAST", " cursed"],
    ["is the ", "MOST", "LEAST", " destructive"],
    ["is the ", "MOST", "LEAST", " dim"],
    ["is the ", "MOST", "LEAST", " disappointing"],
    ["is the ", "MOST", "LEAST", " dreamlike"],
    ["is the ", "MOST", "LEAST", " dry"],
    ["is the ", "MOST", "LEAST", " dusty"],
    ["is the ", "MOST", "LEAST", " dystopian"],
    ["is the ", "MOST", "LEAST", " electric"],
    ["is the ", "MOST", "LEAST", " embarrassing"],
    ["is the ", "MOST", "LEAST", " fake"],
    ["is the ", "MOST", "LEAST", " fictional"],
    ["is the ", "MOST", "LEAST", " forbidden"],
    ["is the ", "MOST", "LEAST", " futuristic"],
    ["is the ", "MOST", "LEAST", " gothic"],
    ["is the ", "MOST", "LEAST", " graphic"],
    ["is the ", "MOST", "LEAST", " greasy"],
    ["is the ", "MOST", "LEAST", " hairy"],
    ["is the ", "MOST", "LEAST", " haunted"],
    ["is the ", "MOST", "LEAST", " hideous"],
    ["is the ", "MOST", "LEAST", " icy"],
    ["is the ", "MOST", "LEAST", " inspiring"],
    ["is the ", "MOST", "LEAST", " Jaws-esque"],
    ["is the ", "MOST", "LEAST", " juicy"],
    ["is the ", "MOST", "LEAST", " lazy"],
    ["is the ", "MOST", "LEAST", " liberal"],
    ["is the ", "MOST", "LEAST", " minimalist"],
    ["is the ", "MOST", "LEAST", " moist"],
    ["is the ", "MOST", "LEAST", " monsterous"],
    ["is the ", "MOST", "LEAST", " mouth-watering"],
    ["is the ", "MOST", "LEAST", " muscular"],
    ["is the ", "MOST", "LEAST", " nerdy"],
    ["is the ", "MOST", "LEAST", " noisy"],
    ["is the ", "MOST", "LEAST", " offensive"],
    ["is the ", "MOST", "LEAST", " pointless"],
    ["is the ", "MOST", "LEAST", " poisonous"],
    ["is the ", "MOST", "LEAST", " predictable"],
    ["is the ", "MOST", "LEAST", " pretentious"],
    ["is the ", "MOST", "LEAST", " psychedelic"],
    ["is the ", "MOST", "LEAST", " radioactive"],
    ["is the ", "MOST", "LEAST", " religious"],
    ["is the ", "MOST", "LEAST", " salty"],
    ["is the ", "MOST", "LEAST", " Satanic"],
    ["is the ", "MOST", "LEAST", " sharp"],
    ["is the ", "MOST", "LEAST", " sleazy"],
    ["is the ", "MOST", "LEAST", " slimy"],
    ["is the ", "MOST", "LEAST", " small"],
    ["is the ", "MOST", "LEAST", " spacey"],
    ["is the ", "MOST", "LEAST", " spicy"],
    ["is the ", "MOST", "LEAST", " sticky"],
    ["is the ", "MOST", "LEAST", " stiff"],
    ["is the ", "MOST", "LEAST", " swampy"],
    ["is the ", "MOST", "LEAST", " teen"],
    ["is the ", "MOST", "LEAST", " thirsty"],
    ["is the ", "MOST", "LEAST", " tone deaf"],
    ["is the ", "MOST", "LEAST", " tough"],
    ["is the ", "MOST", "LEAST", " transparent"],
    ["is the ", "MOST", "LEAST", " trashy"],
    ["is the ", "MOST", "LEAST", " tropical"],
    ["is the ", "MOST", "LEAST", " urban"],
    ["is the ", "MOST", "LEAST", " suburban"],
    ["is the ", "MOST", "LEAST", " punk"],
    ["is the ", "MOST", "LEAST", " jazzy"],
    ["is the ", "MOST", "LEAST", " rural"],
    ["is the ", "MOST", "LEAST", " underground"],
    ["is the ", "MOST", "LEAST", " unnecessary"],
    ["is the ", "MOST", "LEAST", " wacky"],
    ["is the ", "MOST", "LEAST", " wrong"],
    ["is the ", "MOST", "LEAST", " rhythmic"],
    ["is the ", "MOST", "LEAST", " dynamic"],
    ["is the ", "MOST", "LEAST", " energetic"],
    ["would make the ", "BEST", "WORST", " video game"],
    ["is the ", "MOST", "LEAST", " likely to get big-budget remake"],
    ["would be the ", "MOST", "LEAST", " fun to watch on a first date"],
    ["would be the ", "MOST", "LEAST", " awkward to watch with your parents"],
    ["would be the ", "MOST", "LEAST", " likely to give a child nightmares"],
    ["would be the ", "MOST", "LEAST", " fun to watch while intoxicated"],
    ["would be the ", "MOST", "LEAST", " appropriate to play at a wedding"],
    ["would be the ", "MOST", "LEAST", " appropriate to play at a funeral"],
    ["would be the ", "MOST", "LEAST", " stressful to live through in real life"],
    ["is the ", "MOST", "LEAST", " likely to be shown in a science class"],
    ["would have the ", "BEST", "WORST", " themed restaurant"],
    ["would have the ", "BEST", "WORST", " escape room theme"],
    ["would have the ", "BEST", "WORST", " fan fiction"],
    ["would have the ", "BEST", "WORST", " action figures"],
    ["would make the ", "BEST", "WORST", " Saturday morning cartoon"],
    ["would make the ", "BEST", "WORST", " Broadway musical"],
    ["would make the ", "BEST", "WORST", " roller coaster"],
    ["would make the ", "BEST", "WORST", " children's bedtime story"],
    ["would have the ", "BEST", "WORST", " breakfast cereal"],
    ["would be the ", "BEST", "WORST", " to have as a lower-back tattoo"],
    ["would be the ", "BEST", "WORST", " to have as a permanent nickname"],
    ["would be the ", "BEST", "WORST", " to be trapped inside for 24 hours"],
    ["has the ", "MOST", "LEAST", " product placement"],
    ["is the ", "MOST", "LEAST", " likely to make someone quezy"],
    ["is the ", "MOST", "LEAST", " likely to make someone cry"],
    ["is the ", "MOST", "LEAST", " likely to contain a subliminal message"],
    ["is the ", "MOST", "LEAST", " likely to be a front for a CIA experiment"],
    ["is the ", "MOST", "LEAST", " likely to be the leader of a high school club"],
    ["is the ", "MOST", "LEAST", " likely to have a theme song that actually slaps"],
    ["is the ", "MOST", "LEAST", " likely to steal your wallet"],
    ["is the ", "MOST", "LEAST", " likely to ghost you after the first date"],
    ["is the ", "MOST", "LEAST", " likely to be a pyramid scheme"],
    ["is the ", "MOST", "LEAST", " likely to be banned from a public library"],
    ["is the ", "MOST", "LEAST", " likely to become a cult classic"],
    ["is the ", "MOST", "LEAST", " likely to feature a Yeti's nipple"],
    ["is the ", "MOST", "LEAST", " likely to feature a stop motion creature"],
    ["is the ", "MOST", "LEAST", " likely to use the term 'glaive' incorrectly"],
    ["has the ", "MOST", "LEAST", " 'Dungeons and Dragons' energy"],
    ["has the ", "MOST", "LEAST", " mountain energy"],
    ["is the ", "MOST", "LEAST", " beastly"],
    ["is the ", "MOST", "LEAST", " green"],
    ["is the ", "MOST", "LEAST", " organic"],
    ["is the ", "MOST", "LEAST", " capitalist"],
    ["is the ", "MOST", "LEAST", " angry"],
    ["is the ", "MOST", "LEAST", " hungry"],
    ["is the ", "MOST", "LEAST", " godly"],
    ["is the ", "MOST", "LEAST", " manly"],
    ["has the ", "MOST", "LEAST", " midnight energy"],
    ["has the ", "MOST", "LEAST", " farm-to-table energy"],
    ["has the ", "MOST", "LEAST", " accurate title"],
    ["has the ", "MOST", "LEAST", " moth energy"],
    ["has the ", "MOST", "LEAST", " bear energy"],
    ["has the ", "MOST", "LEAST", " bat energy"],
    ["has the ", "MOST", "LEAST", " wolf energy"],
    ["is the ", "MOST", "LEAST", " goblin mode"],
    ["has the ", "MOST", "LEAST", " stars"],
    ["has the ", "MOST", "LEAST", " athletic cast"],
    ["has the ", "MOST", "LEAST", " lazer energy? pew pew"],
    ["is ", "MOST", "LEAST", " memeable"],
    ["is the ", "MOST", "LEAST", " robotic"],
    ["is the ", "MOST", "LEAST", " down-to-Earth"],
    ["has the ", "MOST", "LEAST", " creatures"],
    ["has the ", "MOST", "LEAST", " lunar energy"],
    ["is the ", "MOST", "LEAST", " family-friendly"],
    ["has the ", "MOST", "LEAST", " exotic locations"],
    ["is the ", "MOST", "LEAST", " aquatic"],
    ["has the ", "MOST", "LEAST", " mall-walker energy"],
    ["has the ", "MOST", "LEAST", " gas"],
    ["is the ", "MOST", "LEAST", " heavy metal"],
    ["is the ", "MOST", "LEAST", " hip-hop"],
    ["is the ", "MOST", "LEAST", " electronic"],
    ["has the ", "MOST", "LEAST", " folk energy"],
    ["is the ", "MOST", "LEAST", " classical"],
    ["is the ", "MOST", "LEAST", " British"],
    ["is the ", "MOST", "LEAST", " grunge"],
    ["is the ", "MOST", "LEAST", " brainy"],
    ["is the ", "MOST", "LEAST", " ballet-like"],
    ["is the ", "MOST", "LEAST", " operatic"],
    ["is the ", "MOST", "LEAST", " orchestral"],
    ["has the ", "MOST", "LEAST", " Disney energy"],
    ["has the ", "MOST", "LEAST", " epic quest"],
    ["is the ", "MOST", "LEAST", " likely to be name-dropped in a rap"],
]

def addEllipsisIfTooLong(word, max_len=50):
    if len(word) > max_len:
        word = word[: max_len - 1] + "…"
    return word

def advance_state(current_state):
    """Calculates the next chronological step in the state pattern."""
    try:
        return BracketState(current_state.value + 1)
    except ValueError:
        return BracketState.INTRO


# def apply_duotone_poster_background(
#     base_img,
#     poster_path,
#     color_scheme,
#     opacity=0.15,
#     contrast=2.2,
#     grain_sigma=45,
#     grain_alpha=0.35,
# ):
#     """
#     Crops poster to fill the bracket canvas, applies high-contrast duotone + film grain
#     with automatic dark/light polarity detection so dark themes never invert into a negative.
#     """
#     if not poster_path or not poster_path.exists():
#         return base_img

#     try:
#         with Image.open(poster_path) as raw_poster:
#             poster = ImageOps.fit(raw_poster.convert("RGB"), base_img.size, method=Image.Resampling.LANCZOS)

#             gray = ImageOps.grayscale(poster)
#             gray = ImageEnhance.Contrast(gray).enhance(contrast)

#             # Compare perceived brightness of canvas_color vs track_color
#             def luminance(color_val):
#                 r, g, b = ImageColor.getrgb(color_val)
#                 return 0.299 * r + 0.587 * g + 0.114 * b

#             canvas_lum = luminance(color_scheme["canvas_color"])
#             track_lum = luminance(color_scheme["track_color"])

#             if canvas_lum < track_lum:
#                 # DARK THEME: Keep shadows dark (canvas_color) and highlights bright (track_color or text_color)
#                 dark_tone = color_scheme["canvas_color"]
#                 light_tone = color_scheme["track_color"]
#             else:
#                 # LIGHT THEME: Keep shadows dark (track_color) and highlights bright (canvas_color)
#                 dark_tone = color_scheme["track_color"]
#                 light_tone = color_scheme["canvas_color"]

#             duotone = ImageOps.colorize(
#                 gray,
#                 black=dark_tone,
#                 white=light_tone,
#             ).convert("RGB")

#             if grain_sigma > 0 and grain_alpha > 0:
#                 noise = Image.effect_noise(base_img.size, grain_sigma).convert("RGB")
#                 grained = ImageChops.overlay(duotone, noise)
#                 duotone = Image.blend(duotone, grained, alpha=grain_alpha)

#             return Image.blend(base_img, duotone, alpha=opacity)

#     except Exception as err:
#         print(f"⚠️ Could not render background winner poster ({poster_path}): {err}")
#         return base_img


def calculate_poll_duration():
    """Calculates seconds until target expiration time (17:59:50 tomorrow)."""
    LOCAL_TZ = ZoneInfo("America/New_York")
    now = datetime.now(LOCAL_TZ)
    target_today = now.replace(hour=17, minute=59, second=50, microsecond=0)
    target_time = target_today + timedelta(days=1)
    return max(1, int((target_time - now).total_seconds()))

def date_to_integer(dt_time):
    return 10000*dt_time.year + 100*dt_time.month + dt_time.day

def draw_bracket_text_node(
    drawing_object,
    x,
    y,
    text,
    font,
    font_size,
    color_scheme,
    node_line_length,
    track_offset,
    title_text="???",
    align="left",
):
    raw_label = strip_year_from_title(text) if text else title_text
    display_text = addEllipsisIfTooLong(raw_label, max_len=31)
    color = color_scheme["text_color"] if text else color_scheme["muted_text_color"]

    # Draw horizontal bracket line
    drawing_object.line(
        [(x, y + track_offset), (x + node_line_length, y + track_offset)],
        fill=color_scheme["track_color"],
        width=color_scheme["track_width"],
    )

    # Calculate text X position and Pillow anchor based on alignment
    if align == "center":
        text_x = x + (node_line_length // 2)
        anchor = "mm"
    elif align == "right":
        text_x = x + node_line_length
        anchor = "rm"
    else:  # "left"
        text_x = x
        anchor = "lm"

    # Render text cleanly above line with background outline stroke
    # drawing_object.text(
    #     (text_x, y),
    #     display_text,
    #     fill=color,
    #     font=font,
    #     anchor=anchor,
    #     stroke_width=3,
    #     stroke_fill=color_scheme["canvas_color"],
    # )
    drawing_object.text(
            (text_x, y),
            display_text,
            fill=color,
            font=font,
            anchor=anchor,
            stroke_width=2,
            stroke_fill=color_scheme["canvas_color"],
        )

def crop_poster_to_size(poster_path, target_size, centering=(0.5, 0.25)):
    """Loads a poster and crops/scales it cleanly to target_size (width, height)."""
    if not poster_path or not poster_path.exists():
        return None
    try:
        with Image.open(poster_path) as raw_poster:
            return ImageOps.fit(
                raw_poster.convert("RGB"),
                target_size,
                method=Image.Resampling.LANCZOS,
                centering=centering,
            )
    except Exception as err:
        print(f"⚠️ Could not load/crop poster ({poster_path}): {err}")
        return None

def apply_duotone_effect(
    poster_img,
    color_scheme,
    base_img=None,
    opacity=1.0,
    contrast=2.0,
    grain_sigma=45,
    grain_alpha=0.35,
):
    """
    Applies a theme-matched duotone filter + film grain to an already-sized PIL Image.
    If base_img is provided and opacity < 1.0, blends the result over base_img.
    """
    gray = ImageOps.grayscale(poster_img)
    gray = ImageEnhance.Contrast(gray).enhance(contrast)

    def luminance(color_val):
        r, g, b = ImageColor.getrgb(color_val)
        return 0.299 * r + 0.587 * g + 0.114 * b

    if luminance(color_scheme["canvas_color"]) < luminance(color_scheme["track_color"]):
        dark_tone = color_scheme["canvas_color"]
        light_tone = color_scheme["track_color"]
    else:
        dark_tone = color_scheme["track_color"]
        light_tone = color_scheme["canvas_color"]

    duotone = ImageOps.colorize(
        gray,
        black=dark_tone,
        white=light_tone,
    ).convert("RGB")

    if grain_sigma > 0 and grain_alpha > 0:
        noise = Image.effect_noise(poster_img.size, grain_sigma).convert("RGB")
        grained = ImageChops.overlay(duotone, noise)
        duotone = Image.blend(duotone, grained, alpha=grain_alpha)

    if base_img is not None and opacity < 1.0:
        return Image.blend(base_img, duotone, alpha=opacity)

    return duotone


def execute_fsm_step(current_state, state, expires_in_seconds, emojis):
    """Dispatches execution for a single BracketState and returns success status."""
    if current_state == BracketState.INTRO:
        return True

    # State Dispatch Mapping: State -> (handler_function, args)
    dispatch_map = {
        # Quarterfinals
        BracketState.CHARTQ1: (process_chart_stage, (state, "0")),
        BracketState.MATCHQ1: (process_match_stage, (state, "0")),
        BracketState.POLL_Q1:  (process_poll_stage,  (state, "0", expires_in_seconds, emojis)),

        BracketState.CHARTQ2: (process_chart_stage, (state, "1")),
        BracketState.MATCHQ2: (process_match_stage, (state, "1")),
        BracketState.POLL_Q2:  (process_poll_stage,  (state, "1", expires_in_seconds, emojis)),

        BracketState.CHARTQ3: (process_chart_stage, (state, "2")),
        BracketState.MATCHQ3: (process_match_stage, (state, "2")),
        BracketState.POLL_Q3:  (process_poll_stage,  (state, "2", expires_in_seconds, emojis)),

        BracketState.CHARTQ4: (process_chart_stage, (state, "3")),
        BracketState.MATCHQ4: (process_match_stage, (state, "3")),
        BracketState.POLL_Q4:  (process_poll_stage,  (state, "3", expires_in_seconds, emojis)),

        # Semifinals
        BracketState.CHARTS1: (process_chart_stage, (state, "4")),
        BracketState.MATCHS1: (process_match_stage, (state, "4")),
        BracketState.POLL_S1:  (process_poll_stage,  (state, "4", expires_in_seconds, emojis)),

        BracketState.CHARTS2: (process_chart_stage, (state, "5")),
        BracketState.MATCHS2: (process_match_stage, (state, "5")),
        BracketState.POLL_S2:  (process_poll_stage,  (state, "5", expires_in_seconds, emojis)),

        # Finals
        BracketState.CHARTFI: (process_chart_stage, (state, "6")),
        BracketState.MATCHFI: (process_match_stage, (state, "6")),
        BracketState.POLL_FI:  (process_poll_stage,  (state, "6", expires_in_seconds, emojis)),
    }

    if current_state in dispatch_map:
        handler, args = dispatch_map[current_state]
        return handler(*args)

    return False

def generate_bracket_graphic(state, color_scheme):
    width, height = 1500, 1000

    # 1. Start with the solid theme canvas color
    img = Image.new("RGB", (width, height), color=color_scheme["canvas_color"])

    # 2. Layer the latest poll winner's poster as a subtle duotone background
    latest_winner = get_latest_poll_winner(state)
    if latest_winner:
        winner_poster_path = get_poster_path(latest_winner)
        cropped_poster = crop_poster_to_size(winner_poster_path, (width, height), centering=(0.5, 0.5))
        # img = apply_duotone_poster_background(
        #     base_img=img,
        #     poster_path=cropped_poster,
        #     color_scheme=color_scheme,
        #     opacity=0.25,
        #     contrast=0.88,
        #     grain_sigma=50,
        #     grain_alpha=0.75,
        # )
        if cropped_poster:
            img = apply_duotone_effect(
                cropped_poster,
                color_scheme=color_scheme,
                base_img=img,
                opacity=0.7,
                contrast=0.33,
                grain_sigma=55,
                grain_alpha=0.257,
            )
    draw = ImageDraw.Draw(img)

    # Font sizing control variable
    font_size = 52

    try:
        my_font = ImageFont.truetype(color_scheme["font_path"], size=font_size)
    except Exception as font_err:
        print(f"⚠️ Custom legibility font not found, falling back to system default: {font_err}")
        try:
            my_font = ImageFont.load_default(size=font_size)
        except Exception:
            my_font = ImageFont.load_default()

    # --- HORIZONTAL (X) CONTROL VARIABLES ---
    margin_x = 50
    node_line_length = 340
    col_gap = 190
    track_offset = 26

    col1_x = margin_x
    col2_x = col1_x + node_line_length + col_gap
    col3_x = col2_x + node_line_length + col_gap

    # --- VERTICAL (Y) CONTROL VARIABLES ---
    top_margin = 120      # Starting Y position for Seed 1 (leaves room for header)
    pair_gap = 60         # Vertical space between Home and Away inside a single match
    match_gap = 185       # Vertical space from one Quarterfinal match to the next

    # Quarterfinal Y coordinates (4 pairs = 8 slots)
    q1_home_y = top_margin
    q1_away_y = q1_home_y + pair_gap

    q2_home_y = q1_away_y + match_gap
    q2_away_y = q2_home_y + pair_gap

    q3_home_y = q2_away_y + match_gap
    q3_away_y = q3_home_y + pair_gap

    q4_home_y = q3_away_y + match_gap
    q4_away_y = q4_home_y + pair_gap

    # Semifinal Y coordinates (auto-centered around the midpoints of Q1/Q2 and Q3/Q4)
    s1_mid_y = (q1_away_y + q2_home_y) / 2
    s1_home_y = s1_mid_y - (pair_gap / 2)
    s1_away_y = s1_mid_y + (pair_gap / 2)

    s2_mid_y = (q3_away_y + q4_home_y) / 2
    s2_home_y = s2_mid_y - (pair_gap / 2)
    s2_away_y = s2_mid_y + (pair_gap / 2)

    # Finals Y coordinates (auto-centered around the midpoint of S1 and S2)
    fi_mid_y = (s1_away_y + s2_home_y) / 2
    fi_home_y = fi_mid_y - (pair_gap / 2)
    fi_away_y = fi_mid_y + (pair_gap / 2)

    match_list = state["matches"]

    # BORDER BOX
    border_track_width = color_scheme["track_width"] * 4
    draw.line([(0, 0), (width, 0)], fill=color_scheme["border_color"], width=border_track_width)
    draw.line([(width - 2, 0), (width - 2, height)], fill=color_scheme["border_color"], width=border_track_width)
    draw.line([(0, height - 2), (width, height - 2)], fill=color_scheme["border_color"], width=border_track_width)
    draw.line([(0, 0), (0, height)], fill=color_scheme["border_color"], width=border_track_width)

    border_track_width = color_scheme["track_width"] * 2
    draw.line([(0, 0), (width, 0)], fill=color_scheme["track_color"], width=border_track_width)
    draw.line([(width - 2, 0), (width - 2, height)], fill=color_scheme["track_color"], width=border_track_width)
    draw.line([(0, height - 2), (width, height - 2)], fill=color_scheme["track_color"], width=border_track_width)
    draw.line([(0, 0), (0, height)], fill=color_scheme["track_color"], width=border_track_width)

    # CONNECTING LINES
    # Q1 & Q2 -> S1
    draw.line(
        [(col1_x + node_line_length, q1_away_y + track_offset), (col2_x, s1_home_y + track_offset)],
        fill=color_scheme["track_color"],
        width=color_scheme["track_width"],
    )
    draw.line(
        [(col1_x + node_line_length, q2_home_y + track_offset), (col2_x, s1_away_y + track_offset)],
        fill=color_scheme["track_color"],
        width=color_scheme["track_width"],
    )

    # Q3 & Q4 -> S2
    draw.line(
        [(col1_x + node_line_length, q3_away_y + track_offset), (col2_x, s2_home_y + track_offset)],
        fill=color_scheme["track_color"],
        width=color_scheme["track_width"],
    )
    draw.line(
        [(col1_x + node_line_length, q4_home_y + track_offset), (col2_x, s2_away_y + track_offset)],
        fill=color_scheme["track_color"],
        width=color_scheme["track_width"],
    )

    # S1 & S2 -> Finals
    draw.line(
        [(col2_x + node_line_length, s1_away_y + track_offset), (col3_x, fi_home_y + track_offset)],
        fill=color_scheme["track_color"],
        width=color_scheme["track_width"],
    )
    draw.line(
        [(col2_x + node_line_length, s2_home_y + track_offset), (col3_x, fi_away_y + track_offset)],
        fill=color_scheme["track_color"],
        width=color_scheme["track_width"],
    )

    text_nodes = [
        # QUARTERFINALS (Col 1 - Left Aligned)
        {"x": col1_x, "y": q1_home_y, "text": match_list["0"]["home"], "title_text": "Seed 1", "align": "left"},
        {"x": col1_x, "y": q1_away_y, "text": match_list["0"]["away"], "title_text": "Seed 8", "align": "left"},
        {"x": col1_x, "y": q2_home_y, "text": match_list["1"]["home"], "title_text": "Seed 4", "align": "left"},
        {"x": col1_x, "y": q2_away_y, "text": match_list["1"]["away"], "title_text": "Seed 5", "align": "left"},
        {"x": col1_x, "y": q3_home_y, "text": match_list["2"]["home"], "title_text": "Seed 2", "align": "left"},
        {"x": col1_x, "y": q3_away_y, "text": match_list["2"]["away"], "title_text": "Seed 7", "align": "left"},
        {"x": col1_x, "y": q4_home_y, "text": match_list["3"]["home"], "title_text": "Seed 3", "align": "left"},
        {"x": col1_x, "y": q4_away_y, "text": match_list["3"]["away"], "title_text": "Seed 6", "align": "left"},
        # SEMIFINALS (Col 2 - Center Aligned)
        {"x": col2_x, "y": s1_home_y, "text": match_list["4"]["home"], "title_text": "Winner Q1", "align":"left"},
        {"x": col2_x, "y": s1_away_y, "text": match_list["4"]["away"], "title_text": "Winner Q2", "align":"left"},
        {"x": col2_x, "y": s2_home_y, "text": match_list["5"]["home"], "title_text": "Winner Q3", "align":"left"},
        {"x": col2_x, "y": s2_away_y, "text": match_list["5"]["away"], "title_text": "Winner Q4", "align":"left"},
        # FINALS (Col 3 - Right Aligned)
        {"x": col3_x, "y": fi_home_y, "text": match_list["6"]["home"], "title_text": "Winner S1", "align": "right"},
        {"x": col3_x, "y": fi_away_y, "text": match_list["6"]["away"], "title_text": "Winner S2", "align": "right"},
    ]

    for each in text_nodes:
        draw_bracket_text_node(
            draw,
            each["x"],
            each["y"],
            each["text"],
            my_font,
            font_size,
            color_scheme,
            node_line_length,
            track_offset,
            each["title_text"],
            each["align"],
        )

    # Header text
    draw.text(
        (width - 50, height * 1 / 17),
        f"MARS MADNESS BRACKET: WEEK OF {state['week_start']}",
        fill=color_scheme["text_color"],
        font=my_font,
        anchor="rm",
        stroke_width=2,
        stroke_fill=color_scheme["canvas_color"],
    )

    img.save(GRAPHIC_FILE)

    # DYNAMIC ALT TEXT GENERATION
    alt_text = (
        f"Mars Madness Tournament Bracket Chart for the week of {state['week_start']}. "
    )
    alt_text += f"Quarterfinals: 1) {match_list['0']['home'] or 'Seed 1'} vs {match_list['0']['away'] or 'Seed 8'}. "
    alt_text += f"2) {match_list['1']['home'] or 'Seed 4'} vs {match_list['1']['away'] or 'Seed 5'}. "
    alt_text += f"3) {match_list['2']['home'] or 'Seed 2'} vs {match_list['2']['away'] or 'Seed 7'}. "
    alt_text += f"4) {match_list['3']['home'] or 'Seed 3'} vs {match_list['3']['away'] or 'Seed 6'}. "
    alt_text += f"Semifinals: Match 1 has {match_list['4']['home'] or 'Winner Q1'} vs {match_list['4']['away'] or 'Winner Q2'}. "
    alt_text += f"Match 2 has {match_list['5']['home'] or 'Winner Q3'} vs {match_list['5']['away'] or 'Winner Q4'}. "
    alt_text += f"Finals: {match_list['6']['home'] or 'Winner S1'} vs {match_list['6']['away'] or 'Winner S2'}."

    return alt_text

def generate_matchup_graphic(match_label, left_title, right_title, color_scheme):
    """
    Creates a 1200x800 canvas with left and right movie posters side-by-side
    using the daily theme's duotone palette.
    """
    canvas_w, canvas_h = 1200, 800
    top_margin = 4
    side_margin = 4
    spacing = 2

    poster_w = (canvas_w - (side_margin * 2) - spacing) // 2
    poster_h = canvas_h - top_margin - side_margin

    # Match the canvas background to the daily theme
    img = Image.new("RGB", (canvas_w, canvas_h), color=color_scheme["canvas_color"])
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("/System/Library/Fonts/Arial Bold.ttf", size=50)
        fallback_font = ImageFont.truetype("/System/Library/Fonts/Arial Bold.ttf", size=30)
    except Exception:
        font = ImageFont.load_default()
        fallback_font = ImageFont.load_default()

    # Process Left Side Poster
    left_path = get_poster_path(left_title)
    left_cropped = crop_poster_to_size(left_path, (poster_w, poster_h), centering=(0.5, 0.25))
    if left_cropped:
        left_duotone = apply_duotone_effect(
            left_cropped,
            color_scheme=color_scheme,
            contrast=1.7,
            grain_sigma=55,
            grain_alpha=0.257,
        )
        img.paste(left_duotone, (side_margin, top_margin))
    else:
        draw.rectangle(
            [side_margin, top_margin, side_margin + poster_w, top_margin + poster_h],
            outline="#ff5555",
            width=4,
        )
        draw.text(
            (side_margin + poster_w // 2, top_margin + poster_h // 2),
            f"[missing poster for\n{left_title}]",
            fill="#ff5555",
            font=fallback_font,
            anchor="mm",
            align="center",
        )

    # Process Right Side Poster
    right_path = get_poster_path(right_title)
    right_cropped = crop_poster_to_size(right_path, (poster_w, poster_h), centering=(0.5, 0.25))
    if right_cropped:
        right_duotone = apply_duotone_effect(
            right_cropped,
            color_scheme=color_scheme,
            contrast=1.7,
            grain_sigma=55,
            grain_alpha=0.257,
        )
        img.paste(right_duotone, (side_margin + poster_w + spacing, top_margin))
    else:
        x_start = side_margin + poster_w + spacing
        draw.rectangle(
            [x_start, top_margin, x_start + poster_w, top_margin + poster_h],
            outline="#ff5555",
            width=4,
        )
        draw.text(
            (x_start + poster_w // 2, top_margin + poster_h // 2),
            f"[missing poster for\n{right_title}]",
            fill="#ff5555",
            font=fallback_font,
            anchor="mm",
            align="center",
        )

    # # Centered text (kept dark-outlined so light and dark duotones both stay readable)
    # for offset_x in (3, -3, 0):
    #     fill_color = "#ffeeff" if offset_x == 0 else "#000000"
    #     draw.text(
    #         (canvas_w // 2 + offset_x, canvas_h // 2),
    #         f"{match_label.upper()}\n\n{left_title}\nversus\n{right_title}",
    #         fill=fill_color,
    #         font=font,
    #         anchor="mm",
    #         align="center",
    #         stroke_width=7,
    #         stroke_fill="#000000",
    #     )

    output_path = SCRIPT_DIR / "mars_madness_matchup.png"
    alt_text = ""
    try:
        img.save(output_path)
        print(f"🎉 Matchup graphic successfully saved to: {output_path}")
        alt_text = f"Side by side duotone matchup posters for {match_label}: {left_title} vs {right_title}"
    except Exception as save_err:
        print(f"❌ Critical error saving compilation image to disk: {save_err}")
    return alt_text

def get_daily_theme():
    return THEMES[(date_to_integer(datetime.now())) % len(THEMES)]

def get_latest_poll_winner(state):
    """Returns the winner of the most recently completed match (checking Finals down to Q1)."""
    matches = state.get("matches", {})
    for match_id in ["6", "5", "4", "3", "2", "1", "0"]:
        winner = matches.get(match_id, {}).get("winner")
        if winner:
            return winner
    return state.get("last_weeks_winner")

def get_poster_path(movie_title):
    """Looks up the image file path from the loaded dictionary list."""
    for movie in movieList:
        if isinstance(movie, dict) and movie.get("title") == movie_title:
            # Resolve relative to script directory
            return SCRIPT_DIR / movie.get("image")
    return None

def get_random_question():
    template = random.choice(movieCriteria)
    polarity = random.choice([template[1], template[2]])
    return f"Which movie {template[0]}{polarity}{template[3]}?"


def getMovieHashtag(titleParenthesesDate):
    clean_title = re.sub(r"[^a-zA-Z0-9]", "", titleParenthesesDate)
    return f"#{clean_title}"





def get_poll_winner(poll_id, match_details):
    if DEBUG_MODE:
        simulated_winner = random.choice([match_details["home"], match_details["away"]])
        print(f"🔮 [DEBUG] Simulating winner for poll {poll_id}: {simulated_winner}")
        return simulated_winner

    try:
        status = mastodon.status(poll_id)
        poll = status.get("poll")
        if not poll:
            return None

        # 🚨 SAFETY CHECK: If the poll is still active, do NOT tally the votes yet!
        if not poll.get("expired", False):
            print(f"⚠️ Warning: Poll {poll_id} is still open. Waiting until it closes.")
            return None

        options = poll["options"]
        if options[0]["votes_count"] >= options[1]["votes_count"]:
            return options[0]["title"]
        else:
            return options[1]["title"]
    except Exception as e:
        print(f"Error fetching poll winner: {e}")
        return None



def initialize_new_bracket(last_weeks_winner=None):
    """Initializes a new bracket layout on Monday using the last 8 unique movies, 

    excluding last week's champion to avoid back-to-back appearances.
    """
    recent_movies = []
    
    for movie in movieList:
        title = movie["title"] if isinstance(movie, dict) else movie
        
        # Skip last week's winner
        if last_weeks_winner and title == last_weeks_winner:
            continue
            
        recent_movies.append(title)
        
        # Stop once we have 8 valid entrants
        if len(recent_movies) == 8:
            break

    # Standard 8-team bracket seed matching: 1v8, 4v5, 2v7, 3v6
    state = {
        "current_state": BracketState.INTRO.name,
        "previous_status_id": None,
        "week_start": datetime.now().strftime("%Y-%m-%d"),
        "last_weeks_winner": last_weeks_winner,
        "matches": {
            "0": {
                "home": recent_movies[0],
                "away": recent_movies[7],
                "poll_id": None,
                "winner": None,
                "label": "Quarterfinal 1",
            },  # Monday
            "1": {
                "home": recent_movies[3],
                "away": recent_movies[4],
                "poll_id": None,
                "winner": None,
                "label": "Quarterfinal 2",
            },  # Tuesday
            "2": {
                "home": recent_movies[1],
                "away": recent_movies[6],
                "poll_id": None,
                "winner": None,
                "label": "Quarterfinal 3",
            },  # Wednesday
            "3": {
                "home": recent_movies[2],
                "away": recent_movies[5],
                "poll_id": None,
                "winner": None,
                "label": "Quarterfinal 4",
            },  # Thursday
            "4": {
                "home": None,
                "away": None,
                "poll_id": None,
                "winner": None,
                "label": "Semifinal 1",
            },  # Friday (Winner Q1 vs Winner Q2)
            "5": {
                "home": None,
                "away": None,
                "poll_id": None,
                "winner": None,
                "label": "Semifinal 2",
            },  # Saturday (Winner Q3 vs Winner Q4)
            "6": {
                "home": None,
                "away": None,
                "poll_id": None,
                "winner": None,
                "label": "Finals",
            },  # Sunday (Winner S1 vs Winner S2)
        },
    }
    return state




def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return None


def post_monday_wrapup(state):
    print("Processing Monday wrap-up before resetting the tournament slate...")
    final_match = state["matches"].get("6")

    if final_match and final_match.get("poll_id"):
        champion = final_match.get("winner")
        if not champion:
            champion = get_poll_winner(final_match["poll_id"], final_match)

        if champion:
            week_label = state.get("week_start", "Current Week")
            announcement_text = f"🏆🥇 MARS MADNESS CHAMPION 🥇🏆\nfor the week of {week_label} is...\n\n{champion.upper()}\n\nThanks for voting!\n\n#MarsMadness"

            try:
                print(f"Replying to the last post with championship announcement...")
                media_ids = []
                champ_poster_path = get_poster_path(champion)
                upload_path = champ_poster_path
                mime_type = "image/jpeg"

                # Generate duotone version (runs in both DEBUG_MODE and production so you can inspect the PNG)
                if champ_poster_path and champ_poster_path.exists():
                    try:
                        with Image.open(champ_poster_path) as raw_champ:
                            duotone_champ = apply_duotone_effect(
                                raw_champ.convert("RGB"),
                                color_scheme=get_daily_theme(),
                                contrast=1.6,
                                grain_sigma=35,
                                grain_alpha=0.35,
                            )
                            duotone_champ_path = SCRIPT_DIR / "champion_duotone.png"
                            duotone_champ.save(duotone_champ_path)
                            upload_path = duotone_champ_path
                            mime_type = "image/png"
                    except Exception as filter_err:
                        print(f"⚠️ Could not apply duotone filter to champion poster, using original: {filter_err}")

                if not DEBUG_MODE:
                    if upload_path and upload_path.exists():
                        # Retry loop for uploading media asset (up to 3 attempts)
                        for attempt in range(3):
                            try:
                                print(f"📤 Uploading champion poster for {champion} (Attempt {attempt + 1}/3)...")
                                alt_desc = f"Poster for the film {champion}"
                                media_dict = mastodon.media_post(
                                    media_file=upload_path,
                                    mime_type=mime_type,
                                    description=alt_desc,
                                )
                                media_ids.append(media_dict["id"])
                                break  # Success! Break out of the retry loop.
                            except (MastodonBadGatewayError, MastodonInternalServerError, MastodonServiceUnavailableError) as server_err:
                                code = getattr(server_err, "status_code", "503/Gateway")
                                print(f"⚠️ Gateway Error ({code}) on champion poster upload. Retrying in 10s...")
                                time.sleep(10)
                            except Exception as img_upload_err:
                                logging.error(f"Fatal error uploading champion poster asset: {img_upload_err}", exc_info=True)
                                print("❌ Direct upload failure, aborting retries.")
                                break
                        else:
                            print("⚠️ Poster upload failed after 3 attempts, proceeding with text-only announcement.")

                    mastodon.status_post(
                        status=announcement_text,
                        in_reply_to_id=state.get("previous_status_id") or final_match["poll_id"], 
                        media_ids=media_ids if media_ids else None,
                        visibility="public",
                    )
                else:
                    print(f"[DEBUG] Simulated Champion Post Deployment:\n{announcement_text}")
                    
            except Exception as api_err:
                logging.error(f"Failed to post championship announcement reply: {api_err}", exc_info=True)


def process_chart_stage(state, match_key):
    """Generates the bracket update image and replies directly to the immediate previous post."""
    match = state["matches"][match_key]
    match_label = match["label"].upper()
    week_label = state.get("week_start", "Current Week")

    try:
        generated_alt_text = generate_bracket_graphic(state, get_daily_theme())
    except Exception as e:
        logging.error(f"Failed to generate bracket image asset: {e}", exc_info=True)
        generated_alt_text = "Mars Madness tournament bracket update."

    reply_text = f"😈✨ MARS MADNESS BRACKET ✨😈\nfor {match_label}\nweek of {week_label}\n\n#MarsMadness"

    if DEBUG_MODE:
        print(f"[DEBUG] Simulated Chronological Chart Post for {match_label}")
        return True

    for attempt in range(3):
        try:
            media_dict = mastodon.media_post(
                media_file=GRAPHIC_FILE,
                mime_type="image/png",
                description=generated_alt_text,
            )
            
            # Linear chaining rule: Always reply to the immediate past piece of content
            target_reply_id = state.get("previous_status_id")

            status_response = mastodon.status_post(
                status=reply_text,
                in_reply_to_id=target_reply_id, 
                media_ids=[media_dict["id"]],
                visibility="public",
            )
            
            # Update the rolling position placeholder
            state["previous_status_id"] = status_response["id"]
            return True
        except (MastodonBadGatewayError, MastodonInternalServerError, MastodonServiceUnavailableError) as server_err:
            # Pull status code safely from .args[1] or fallback gracefully
            code = server_err.args[1] if len(server_err.args) > 1 else "503/Gateway"
            print(f"⚠️ Gateway Error ({code}) on graphic. Retrying in 10s...")
            time.sleep(10)
        except Exception as e:
            logging.error(f"Fatal exception during chart attachment step: {e}", exc_info=True)
            break
    return False

def process_match_stage(state, match_key):
    """Generates the side-by-side poster image and posts it to the linear chain."""
    match = state["matches"][match_key]
    match_label = match["label"]
    alt_text = ""

    # Dynamic fallback checks to match standard poll logic safety parameters
    if not match["home"] or not match["away"]:
        fallback_movies = random.sample(movieList, 2)
        if not match["home"]: 
            match["home"] = fallback_movies[0]["title"] if isinstance(fallback_movies[0], dict) else fallback_movies[0]
        if not match["away"]: 
            match["away"] = fallback_movies[1]["title"] if isinstance(fallback_movies[1], dict) else fallback_movies[1]

    try:
        print(f"🎨 Generating poster matchup matrix for {match_label}...")
        alt_text = generate_matchup_graphic(match_label, match["home"], match["away"], get_daily_theme(),)
    except Exception as e:
        logging.error(f"Failed to generate poster matchup asset: {e}", exc_info=True)
        return False

    reply_text = f"😈⚔️ MARS MADNESS MATCHUP ⚔️😈\n{match_label.upper()}:\n{match['home']} vs {match['away']}\n\n#MarsMadness"

    if DEBUG_MODE:
        print(f"[DEBUG] Simulated Chronological Poster Matchup Post for {match_label}")
        return True

    for attempt in range(3):
        try:
            matchup_img_path = SCRIPT_DIR / "mars_madness_matchup.png"
            if not matchup_img_path.exists():
                return False

            media_dict = mastodon.media_post(
                media_file=matchup_img_path,
                mime_type="image/png",
                description=alt_text,
            )
            
            target_reply_id = state.get("previous_status_id")

            status_response = mastodon.status_post(
                status=reply_text,
                in_reply_to_id=target_reply_id, 
                media_ids=[media_dict["id"]],
                visibility="public",
            )
            
            state["previous_status_id"] = status_response["id"]
            return True
        except (MastodonBadGatewayError, MastodonInternalServerError, MastodonServiceUnavailableError) as server_err:
            print(f"⚠️ Gateway Error ({server_err.status_code}) on poster card. Retrying in 10s...")
            time.sleep(10)
        except Exception as e:
            logging.error(f"Fatal exception during poster attachment step: {e}", exc_info=True)
            break
    return False

def process_poll_stage(state, match_key, expires_in_seconds, emojis):
    """Calculates dependencies, parses titles, and publishes the voting poll card."""
    match = state["matches"][match_key]
    
    # Run dynamic missing candidate resolution fallbacks
    if not match["home"] or not match["away"]:
        fallback_movies = random.sample(movieList, 2)
        if not match["home"]: 
            match["home"] = fallback_movies[0]["title"] if isinstance(fallback_movies[0], dict) else fallback_movies[0]
        if not match["away"]: 
            match["away"] = fallback_movies[1]["title"] if isinstance(fallback_movies[1], dict) else fallback_movies[1]

    movie1 = addEllipsisIfTooLong(match["home"])
    movie2 = addEllipsisIfTooLong(match["away"])

    e1, e2 = random.sample(emojis, 2)
    match_label = match["label"].upper()

    post_text = (
        f"{e1}{e2} MARS MADNESS POLL {e2}{e1}\n{match_label}\n"
        f"{get_random_question()}\n\n"
        f"#MarsMadness #poll #Monsterdon {getMovieHashtag(movie1)} {getMovieHashtag(movie2)}"
    )

    if DEBUG_MODE:
        print(f"[DEBUG] Simulated Poll Post Deployment:\n{post_text}")
        match["poll_id"] = random.randint(100000, 999999)
        return True

    for attempt in range(3):
        try:
            poll = mastodon.make_poll(options=[movie1, movie2], expires_in=expires_in_seconds, multiple=False)
            
            # Linear chaining rule: Always reply to the immediate past piece of content
            target_reply_id = state.get("previous_status_id")

            status_response = mastodon.status_post(
                status=post_text, 
                poll=poll, 
                in_reply_to_id=target_reply_id, 
                visibility="public"
            )
            
            match["poll_id"] = status_response["id"]
            
            # Update the rolling position placeholder
            state["previous_status_id"] = status_response["id"]
            return True
        except (MastodonBadGatewayError, MastodonInternalServerError, MastodonServiceUnavailableError) as server_err:
            print(f"⚠️ Gateway Error ({server_err.status_code}) on poll. Retrying in 10s...")
            time.sleep(10)
        except Exception as e:
            logging.error(f"Fatal error deploying poll entity: {e}", exc_info=True)
            break
    return False

def resolve_and_advance_polls(state):
    """Scans for un-tallied polls, records winners, advances bracket slots, and saves state."""
    state_changed = False

    # 1. Check & tally completed polls
    for m_id, match in state["matches"].items():
        if match["poll_id"] and not match["winner"]:
            winner = get_poll_winner(match["poll_id"], match)
            if winner:
                match["winner"] = winner
                state_changed = True
                print(f"✅ Resolved {match['label']}: Winner is {winner}")
            else:
                print(
                    f"⏳ Checked {match['label']} (Poll {match['poll_id']}), but poll is not finalized yet."
                )

    # 2. Advance winners to next round slots
    matches = state["matches"]
    if matches["0"]["winner"]: matches["4"]["home"] = matches["0"]["winner"]
    if matches["1"]["winner"]: matches["4"]["away"] = matches["1"]["winner"]
    if matches["2"]["winner"]: matches["5"]["home"] = matches["2"]["winner"]
    if matches["3"]["winner"]: matches["5"]["away"] = matches["3"]["winner"]
    if matches["4"]["winner"]: matches["6"]["home"] = matches["4"]["winner"]
    if matches["5"]["winner"]: matches["6"]["away"] = matches["5"]["winner"]

    # 3. Persist state if changed
    if state_changed:
        save_state(state)

def save_state(state):
    if DEBUG_MODE:
        print(f"🤖 [DEBUG] Skipping disk write to {STATE_FILE.name} (Current state: {state.get('current_state')})")
        return

    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=4)

def strip_year_from_title(title):
    """Removes a trailing '(YYYY)' release year for cleaner display."""
    return re.sub(r"\s*\(\d{4}\)$", "", title).strip()

def main():
    # 1. Load context state
    try:
        state = load_state()
        if state is None:
            state = initialize_new_bracket()
        
        current_state = BracketState[state.get("current_state", BracketState.INTRO.name)]
    except Exception as e:
        logging.error(f"FSM Context Resolution Lifecycle Error: {e}", exc_info=True)
        return

    # 2. Check and populate results from previous polls
    resolve_and_advance_polls(state)

    # 3. Dynamic target time math
    expires_in_seconds = calculate_poll_duration()

    # 4. Map day schedules
    weekday = datetime.now().weekday()
    day_schedules = {
        0: [BracketState.WRAP_UP, BracketState.INTRO, BracketState.CHARTQ1, BracketState.MATCHQ1, BracketState.POLL_Q1], 
        1: [BracketState.CHARTQ2, BracketState.MATCHQ2, BracketState.POLL_Q2],                                          
        2: [BracketState.CHARTQ3, BracketState.MATCHQ3, BracketState.POLL_Q3],                                          
        3: [BracketState.CHARTQ4, BracketState.MATCHQ4, BracketState.POLL_Q4],                                          
        4: [BracketState.CHARTS1, BracketState.MATCHS1, BracketState.POLL_S1],                                          
        5: [BracketState.CHARTS2, BracketState.MATCHS2, BracketState.POLL_S2],                                          
        6: [BracketState.CHARTFI, BracketState.MATCHFI, BracketState.POLL_FI]                                           
    }
    allowed_states = day_schedules.get(weekday, [])

    print(f"--- Running FSM Loop for Weekday {weekday} ---")

    # 5. Continuous Execution Loop
    while current_state in allowed_states:
        print(f"Processing State: {current_state.name} ({current_state.value})")

        # Special case: WRAP_UP handles state reset directly
        if current_state == BracketState.WRAP_UP:
            post_monday_wrapup(state)
            print("Resetting bracket records completely for the new week...")

            # Extract last week's champion from the Finals match (match 6)
            final_match = state.get("matches", {}).get("6", {})
            last_weeks_winner = final_match.get("winner")
            if not last_weeks_winner and final_match.get("poll_id"):
                last_weeks_winner = get_poll_winner(final_match["poll_id"], final_match)

            new_state = initialize_new_bracket(last_weeks_winner=last_weeks_winner)
            state.clear()
            state.update(new_state)

            current_state = BracketState.INTRO
            state["current_state"] = current_state.name
            save_state(state)
            continue

        # Execute standard state logic via dispatch table
        success = execute_fsm_step(current_state, state, expires_in_seconds, EMOJIS)

        if success:
            next_state = advance_state(current_state)
            print(f"State {current_state.name} completed. Advancing to: {next_state.name}")
            
            current_state = next_state
            state["current_state"] = current_state.name
            
            try:
                save_state(state)
            except Exception as e:
                logging.error(f"Failed mid-loop state file write: {e}", exc_info=True)
                break
        else:
            print(f"❌ State execution failed or paused at {current_state.name}. Breaking sequence loop.")
            break

    print(f"Finished schedule loop for today. Current retained machine state: {current_state.name}")

if __name__ == "__main__":
    main()
    # generate_bracket_graphic(load_state(), THEMES[10])
    # state = load_state()
    # generate_matchup_graphic(
    #     state["matches"]["1"]["label"], 
    #     state["matches"]["1"]["home"], 
    #     state["matches"]["1"]["away"], THEMES[10])
    # generate_bracket_graphic(load_state(), random.choice(THEMES))
    # generate_bracket_graphic(load_state(), get_daily_theme())
    # state = load_state()
    # if state:
    #     print("Checking DevilGirlBot for un-tallied polls...")
    #     resolve_and_advance_polls(state)
    #     print("Done!")
    # else:
    #     print("⚠️ Could not load state file.")
