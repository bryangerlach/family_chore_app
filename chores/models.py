import hashlib
from django.db import models
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.utils import timezone


# ==========================================
#  CORE PROFILES
# ==========================================

class Profile(models.Model):
    USER_TYPE_CHOICES = (
        ('child', 'Child'),
        ('parent', 'Parent'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    name = models.CharField(max_length=50)
    user_type = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='child')
    pin = models.CharField(max_length=4, blank=True, null=True, help_text="4-digit PIN for kids")
    emoji = models.CharField(max_length=10, default="👦", help_text="Profile icon emoji")

    def get_stars_balance(self):
        # Sum all ledger entries (task earnings, coin store purchases, refunds, etc.)
        total_stars = StarLedger.objects.filter(child=self).aggregate(
            total=models.Sum('amount')
        )['total'] or 0
        return total_stars
        
    def get_coin_balance(self):
        return sum(t.amount for t in self.coin_transactions.all())

    def __str__(self):
        return f"{self.name} ({self.user_type})"


# ==========================================
#  TASKS & DAILY TRACKING
# ==========================================

class Task(models.Model):
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='task_images/', blank=True, null=True)
    star_value = models.PositiveIntegerField(default=1, help_text="Stars earned when approved")
    
    # Stores allowed weekdays as comma-separated integers (0=Sun, 1=Mon, 2=Tue, 3=Wed, 4=Thu, 5=Fri, 6=Sat)
    allowed_days = models.CharField(
        max_length=20, 
        default="0,1,2,3,4,5,6", 
        help_text="Comma-separated days: 0=Sun, 1=Mon, 2=Tue, 3=Wed, 4=Thu, 5=Fri, 6=Sat"
    )

    def __str__(self):
        return f"{self.title} ({self.star_value} ⭐)"


class DailyTaskStatus(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('waiting', 'Waiting for Approval'),
        ('approved', 'Approved'),
        ('denied', 'Denied'),
    )
    child = models.ForeignKey(Profile, on_delete=models.CASCADE)
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    date = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    def __str__(self):
        return f"{self.child.name} - {self.task.title} ({self.status})"


# ==========================================
#  REWARDS & REDEMPTIONS
# ==========================================

class Reward(models.Model):
    REWARD_TYPES = [
        ('recurring', 'Recurring (Unlimited)'),
        ('one_time', 'One-Time Only (Never again once claimed)'),
        ('weekly', 'Once Per Week (Resets every Sunday)'),
    ]

    title = models.CharField(max_length=100)
    star_cost = models.IntegerField(default=0, help_text="Stars required to redeem")
    description = models.TextField(blank=True, null=True)
    reward_type = models.CharField(max_length=20, choices=REWARD_TYPES, default='recurring')
    is_one_time = models.BooleanField(default=False)  # Kept for backward compatibility

    def __str__(self):
        return f"{self.title} ({self.star_cost} ⭐)"


class RedemptionLog(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('denied', 'Denied'),
    ]
    child = models.ForeignKey(Profile, on_delete=models.CASCADE)
    reward = models.ForeignKey(Reward, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    redeemed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.child.name} requested {self.reward.title} ({self.status})"

class StarLedger(models.Model):
    child = models.ForeignKey(Profile, on_delete=models.CASCADE)
    amount = models.IntegerField() # Positive for earned, negative for spent/redeemed
    reason = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)


# ==========================================
#  COIN ECONOMY & STORE
# ==========================================

class CoinStoreItem(models.Model):
    title = models.CharField(max_length=100, help_text="e.g., 1 Star Point")
    coin_cost = models.PositiveIntegerField(default=10)
    star_value_granted = models.PositiveIntegerField(default=0, help_text="Stars granted when bought")
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.title} ({self.coin_cost} 🪙)"


class CoinLedger(models.Model):
    child = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='coin_transactions')
    amount = models.IntegerField(help_text="Positive for earned, negative for spent")
    reason = models.CharField(max_length=200)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.child.name}: {self.amount:+d} coins ({self.reason})"


# ==========================================
#  QUIZ HUB & TRACKING
# ==========================================

class QuizQuestion(models.Model):
    QUESTION_TYPES = [
        ('math', 'Math Problem'),
        ('reading', 'Reading Comprehension'),
    ]
    
    child = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='quiz_questions', null=True, blank=True)
    question_type = models.CharField(max_length=20, choices=QUESTION_TYPES, default='math')
    passage = models.TextField(blank=True, null=True, help_text="For reading: the story or paragraph")
    question_text = models.TextField(help_text="The question to answer")
    
    option_a = models.CharField(max_length=100)
    option_b = models.CharField(max_length=100)
    option_c = models.CharField(max_length=100, blank=True, null=True)
    option_d = models.CharField(max_length=100, blank=True, null=True)
    
    CORRECT_CHOICES = [('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D')]
    correct_answer = models.CharField(max_length=1, choices=CORRECT_CHOICES)
    coin_reward = models.PositiveIntegerField(default=5, help_text="Coins earned for correct answer")

    def __str__(self):
        child_name = self.child.name if self.child else "General"
        return f"[{child_name}] [{self.get_question_type_display()}] {self.question_text[:25]}..."


class QuizAttempt(models.Model):
    child = models.ForeignKey(Profile, on_delete=models.CASCADE)
    question = models.ForeignKey(QuizQuestion, on_delete=models.CASCADE)
    solved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        pass


class QuizWrongAttempt(models.Model):
    child = models.ForeignKey(Profile, on_delete=models.CASCADE)
    question = models.ForeignKey(QuizQuestion, on_delete=models.CASCADE)
    option_chosen = models.CharField(max_length=1, blank=True, null=True)  # Tracks 'A', 'B', 'C', or 'D'
    timestamp = models.DateTimeField(auto_now_add=True)


class ArcadeHighScore(models.Model):
    child = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='arcade_high_scores')
    game_key = models.CharField(max_length=50)  # e.g., 'star_dash', 'star_catcher', etc.
    game_title = models.CharField(max_length=100) # e.g., 'Star Dash'
    score = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('child', 'game_key')

    def __str__(self):
        return f"{self.child.name} - {self.game_title}: {self.score}"

class VirtualPet(models.Model):
    child = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name='pet')
    name = models.CharField(max_length=50, default="StarBuddy")
    species = models.CharField(max_length=30, default="Pixel Critter")
    hunger = models.IntegerField(default=100)      # 0 to 100
    happiness = models.IntegerField(default=100)   # 0 to 100
    poop_count = models.IntegerField(default=0)    # Number of poops on screen
    level = models.IntegerField(default=1)
    experience = models.IntegerField(default=0)
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} (Lvl {self.level})"

    def feed(self):
        """Restores hunger and awards XP."""
        self.hunger = min(100, self.hunger + 25)
        self.experience += 10
        if self.experience >= self.level * 50:
            self.level += 1
            self.experience = 0
        self.save()

    def play(self):
        """Boosts happiness."""
        self.happiness = min(100, self.happiness + 20)
        self.experience += 15
        if self.experience >= self.level * 50:
            self.level += 1
            self.experience = 0
        self.save()

    def get_species_name(self):
        """Evolves pet species based on level milestones!"""
        if self.level >= 5:
            return "Cosmic Phoenix 🦅"
        elif self.level >= 3:
            return "Star Dragon 🐲"
        elif self.level >= 2:
            return "Space Sprite 👾"
        return "Pixel Critter 🐣"

    def get_emoji(self):
        """Returns the avatar emoji based on level."""
        if self.level >= 5:
            return "🦅"
        elif self.level >= 3:
            return "🐲"
        elif self.level >= 2:
            return "👾"
        return "🐣"

    def add_xp(self, amount):
        """Handles leveling up and threshold checks."""
        self.experience += amount
        required_xp = self.level * 50
        if self.experience >= required_xp:
            self.level += 1
            self.experience -= required_xp
        self.save()

class ParentNotificationConfig(models.Model):
    parent = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name='notification_config')
    webhook_url = models.URLField(max_length=500, blank=True, null=True, help_text="Webhook URL (Home Assistant, Discord, ntfy.sh, etc.)")
    
    # Notification Event Toggles
    notify_chore_waiting = models.BooleanField(default=True, help_text="Notify when a child requests chore approval")
    notify_reward_requested = models.BooleanField(default=True, help_text="Notify when a child requests a reward")
    notify_quiz_completed = models.BooleanField(default=False, help_text="Notify on quiz activity")

    show_shared_leaderboard = models.BooleanField(default=True, help_text="Allow children to see each other's scores in the arcade")
    
    def __str__(self):
        return f"Notification Config for {self.parent.name}"

class SightWord(models.Model):
    child = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='sight_words')
    word = models.CharField(max_length=50)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('child', 'word')

    def __str__(self):
        return f"{self.child.name}: {self.word}"


class SpellingWord(models.Model):
    # A word is mastered once the child has spelled it correctly 5 more times
    # than incorrectly (for example 5-0, 6-1 or 10-4).
    MASTERY_LEAD = 5

    child = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='spelling_words')
    word = models.CharField(max_length=50)
    sentence = models.TextField(
        blank=True,
        default='',
        help_text="A sentence that uses the word. It is read aloud as a hint while spelling."
    )
    correct_count = models.PositiveIntegerField(default=0)
    wrong_count = models.PositiveIntegerField(default=0)
    last_practiced_at = models.DateTimeField(blank=True, null=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('child', 'word')
        ordering = ('word',)

    @property
    def mastery_lead(self):
        """How many more times the word was spelled correctly than incorrectly."""
        return self.correct_count - self.wrong_count

    @property
    def is_mastered(self):
        """True once the word no longer needs to appear in the practice rotation."""
        return self.mastery_lead >= self.MASTERY_LEAD

    def __str__(self):
        return f"{self.child.name}: {self.word}"


# ==========================================
#  FAMILY ACCESS
# ==========================================

class FamilySettings(models.Model):
    """Single row of household-wide settings, including the shared app passcode."""

    passcode_hash = models.CharField(max_length=255, blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def load(cls):
        settings_obj, _ = cls.objects.get_or_create(pk=1)
        return settings_obj

    @classmethod
    def get_settings(cls):
        return cls.objects.filter(pk=1).first()

    @property
    def has_passcode(self):
        return bool(self.passcode_hash)

    def set_passcode(self, raw_passcode):
        self.passcode_hash = make_password(raw_passcode)
        self.save()

    def check_passcode(self, raw_passcode):
        return self.has_passcode and check_password(raw_passcode, self.passcode_hash)

    def session_token(self):
        """Changes whenever the passcode changes, invalidating older sessions."""
        if not self.passcode_hash:
            return ''
        return hashlib.sha256(self.passcode_hash.encode('utf-8')).hexdigest()

    def __str__(self):
        return "Family settings (passcode set)" if self.has_passcode else "Family settings (no passcode)"