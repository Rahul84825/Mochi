"""Small, offline dialogue layer shared by text and local dictation."""
import random
import re
import threading
import time
from core.social_engine import SocialEngine


def normalize_chat(text):
    """Normalize speech for conversation only. Never modify a draft or app command."""
    s = re.sub(r"[^a-z0-9]+", " ", text.lower().replace("’","").replace("'","")).strip()
    s = re.sub(r"\b(?:uh+|um+|erm+|actually|basically|you know|i mean)\b", " ", s)
    s = " ".join(s.split())
    s = re.sub(r"^(?:(?:well|so|okay|ok|hey|hi|hello|mochi|jarvis|tell me|please|can you|could you|would you|just wondering|by the way) )+(?=how|what|i |im |feeling|am |bored)", "", s)
    s = re.sub(r"(?: (?:buddy|mate|bro|mochi|jarvis|please|yaar|by the way|tell me))+$", "", s)
    s = re.sub(r"\b(how|what) \1\b", r"\1", s)
    s = re.sub(r"\b(?:ur|youre|yourr|ya) day\b", "your day", s)
    if re.fullmatch(r"(?:how(?:s|z| is| s| was| has| did|s been)? (?:your|you|the) day(?:s)?|how(?:s| is| was| did) (?:today|things) (?:going )?for you)(?: (?:been|going|goin|go|went|coming along|looking|so far|today|till now|until now|like|for you|is going|was|right now))*", s):
        return 'how is your day'
    if re.fullmatch(r"how (?:did|do) you spend (?:your day|today)|how (?:has|is) (?:the )?day been treating you",s):
        return 'how was your day'
    s = re.sub(r"^(?:i am|i m|im|am|ive been|i have been|i was) (?:just |really |kinda |kind of )?(?:feeling|getting) ", "i feel ", s)
    if re.fullmatch(r"(?:(?:im|i am|i feel|i m|feeling|am|getting|i get) )(?:(?:very|really|quite|too|so|a little|a bit|kind of|kinda|little|pretty|just|super|extremely) )*(?:bored|bore|board|boring|bored out of my mind)(?: (?:right now|today|at the moment|now|here|a lot|only|what should i do|what can i do))*",s):
        return "im bored"
    if re.fullmatch(r"(?:i have|ive got|theres) nothing to do(?: today| right now)?|(?:im |i am )?bored (?:right )?now", s):
        return 'im bored'
    return s


class SmallTalk:
    def __init__(self):
        self.social = SocialEngine()
        self.previous = {}
        self.topic = None
        self.until = 0
        self.lock = threading.Lock()

    def choose(self, key, *answers):
        options = [a for a in answers if a != self.previous.get(key)]
        result = random.choice(options or answers)
        self.previous[key] = result
        return result

    def reply(self, text):
        with self.lock:
            if time.monotonic() > self.until:
                self.topic = None
            old = self.topic
            self.topic = None
            s = normalize_chat(text)
            s = re.sub(r"^(?:please |can you |could you |would you )", "", s)
            s = re.sub(r" (?:please|buddy|mate|bro|mochi)$", "", s)
            result = self.respond(s,old)
            if result:
                self.until = time.monotonic()+90
            return result

    def respond(self,s,old):
        pick = self.choose
        def is_a(pattern):
            return re.fullmatch(pattern,s)
        if is_a(r"cancel|stop|never mind|forget it|hide|wake up|go to sleep"):
            return None
        if is_a(r"(?:i have|ive got|wanna hear|want to hear|can i tell you) (?:a |another )?joke"):
            self.topic='setup'
            return pick('setup',"Go on, I'm listening.","Let's hear it. I'll try to keep a straight face.")
        if is_a(r"just kidding|i was (?:only )?joking|im joking|that was a joke"):
            return pick('kidding',"You had me for a second there.","I walked right into that one.")
        if old=='setup' and s!='knock knock':
            if s.startswith(('why ','what ','how ')):
                self.topic='punch'
                return "I give up. What's the answer?"
            self.topic = "offer"
            return pick('reaction',"I wasn't expecting that. My turn?","Okay, you've set the bar. Want one from me?")
        if old=='knock':
            self.topic = 'punch'
            return s.capitalize()[:45] + " who?"
        if old=='punch':
            return pick("punch","Okay, you got me. My turn?","I walked right into that one. Got another?")
        if is_a(r"knock knock"):
            self.topic = 'knock'
            return "Who's there?"
        if is_a(r"(?:tell me |give me |say )?(?:another(?: one)?|one more|more|again)|yes please|sure|yes|go on"):
            if old in ('fact','roast','joke'):
                self.topic = old
                return self.social.handle_followup('another one').removeprefix('Here is a fun fact: ')
            if old=='offer':
                s='tell me a joke'
            elif old=='chat':
                return pick('chat',"What part of today is still on your mind?","What's been taking up most of your energy?")
            elif old=='game':
                return pick('game',"Would you rather pause time or rewind ten seconds?","If you had a secret room, what would you put in it?")
            else:
                return None
        if is_a(r"(?:tell |give |crack |say |got |know )?(?:me |us )?(?:a |an |some |another |any )?(?:(?:programming|tech|coding|computer|funny|dad) )?jokes?|make me laugh|say something funny|tell me something funny"):
            self.topic='joke'
            category = next((w for w in ('coding','tech','programming','computer') if w in s),None)
            return self.social.get_joke(category)
        if is_a(r"(?:tell |give |share )?(?:me )?(?:a |an |another |some )?(?:fun |cool |interesting )?facts?|tell me something (?:interesting|new)"):
            self.topic='fact'
            return self.social.get_fun_fact().removeprefix('Here is a fun fact: ')
        if is_a(r"roast me|give me a roast"):
            self.topic='roast'
            return self.social.get_roast()
        if is_a(r"ha(?: ha)+|(?:ha){2,}|lol|lmao|(?:thats|that was|youre) (?:so )?(?:funny|hilarious)|good one"):
            self.topic='offer'
            return pick('laugh',"I'll take that laugh as a win. Want another?","That one earned a second round, then?")
        if is_a(r"that (?:wasnt funny|was bad)|not funny|bad joke"):
            return pick('miss',"Fair. That one's going back in the drawer.","Tough crowd. I'll spare you the sequel.")
        if is_a(r"how(?: are| r|re)? (?:u|you)(?: doing| feeling| going)?(?: today| lately| right now)?|how (?:you|u) (?:are|r)(?: doing)?|how do you feel|how have you been|how are things|how(?:s| is) it going|what about you|and you|you"):
            return pick('well',"Doing well. What's been the best part of your day?","Pretty good. How are things on your end?","I'm in a curious mood. What's on your mind?")
        if is_a(r"how(?:s| is| was| did) (?:your|ur) day(?: going| go| been| so far| today)?|how has your day been"):
            return pick('day',"Quiet so far. You just gave me someone to talk to. How was yours?","A little detective work, a little windowsill time. How's your day going?")
        if is_a(r"how(?:s| is)? it(?:s| is)? (?:going to|gonna) be|how (?:will|is) (?:my day|today|tomorrow)(?: be| going to be)?"):
            return pick('future',"Hard to predict. Is there something coming up you're thinking about?","Let's give it a good start. What's the first thing on your list?")
        if is_a(r"what(?:s| are|re)? (?:you|u)(?: are| r)? (?:doing|up to)(?: now| right now| today)?|whats up|sup|what are you working on"):
            return pick('doing',"Keeping you company. What are you working on?","Trying to figure out where all the missing socks go. Any leads?","Taking a break from detective work. What's up?")
        if is_a(r"(?:i am |im |i feel |feeling |its |it was |pretty |very |so |a bit |really )*(?:sad|bad|lonely|stressed|upset|down|anxious|not (?:good|great|okay|fine)|having a bad day)|(?:my day was |i had a |it was a )?(?:bad|rough|terrible)(?: day)?"):
            self.topic='chat'
            return pick('rough',"That sounds rough. Want to talk about it?","I'm here. Want to tell me what happened?")
        if is_a(r"(?:im |i am |i feel |feeling )?(?:so |really |very )?(?:tired|sleepy|exhausted|worn out)"):
            return pick('tired',"Long day? Maybe take a minute before the next thing.","Sounds like a break might help. What's still on your plate?")
        if is_a(r"(?:im |i am |i feel |feeling )?(?:so |really )?bored"):
            self.topic='offer'
            return pick('bored',"Want a joke? I've been saving one.","I've got a few jokes. Want to hear one?")
        if is_a(r"(?:im |i am |feeling |im doing |i feel |pretty |really |it was |its |my day was )*(?:good|great|fine|happy|awesome|okay|fantastic|well|not bad)(?: thanks)?"):
            return pick('good',"Glad to hear it. Anything fun happen?","Nice. What's next for you today?")
        if is_a(r"(?:ask me |give me )?(?:a )?(?:random |fun )?question|lets play|would you rather"):
            self.topic='game'
            return pick('question',"Would you rather understand every animal or speak every language?","What would you build if you had a free weekend and no deadlines?")
        if is_a(r"who are you|what(?:s| is) your name|introduce yourself|are you (?:a |an )?(?:real|human|person|bot|ai|robot|real person)"):
            return pick('identity',"I'm Mochi, your virtual detective cat. I live on this desktop.","I'm Mochi, a desktop assistant with a very serious hat.")
        if is_a(r"thank(?:s| you)(?: so much| a lot)?|appreciate it|cheers"):
            return pick('thank',"Anytime.","Glad I could help.","You've got it.")
        if is_a(r"good (?:morning|afternoon|evening)|hello|hi|hey|namaste|hey there|hi there"):
            return pick('hello',"Hey! What's on your mind?","Good to see you. How's it going?","Hi there. What are we up to today?")
        if is_a(r"bye|goodbye|see you(?: later)?|good night|goodnight"):
            return pick('bye',"Take care. Call me when you need me.","See you later. I'll be right here.")
        if is_a(r"i love you|youre (?:the best|amazing|cute)|nice work|well done|good job"):
            return pick('kind',"Thanks. I'm tipping my hat to you.","That's kind of you. Glad we're a team.")
        if is_a(r"help|what can (?:you|u) do|what are (?:your|ur) capabilities"):
            return pick('help',"Try a joke, a fact, or a quick chat. I can also walk, nap, or climb onto a message box.","Ask how my day is going, say knock knock, or tell me to stand on a desktop icon.")
        return None
