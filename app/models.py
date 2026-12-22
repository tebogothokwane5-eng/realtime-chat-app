from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from .extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False,
        index=True
    )

    email = db.Column(
        db.String(255),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    # Optional public profile information.
    display_name = db.Column(
        db.String(100),
        nullable=True
    )

    bio = db.Column(
        db.String(500),
        nullable=True
    )

    profile_picture = db.Column(
        db.String(255),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)

    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    receiver_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    is_forwarded = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.text("false")
    )

    content = db.Column(
        db.Text,
        nullable=False
    )

    message_type = db.Column(
        db.String(20),
        nullable=False,
        default="text",
        server_default="text"
    )

    image_filename = db.Column(
        db.String(255),
        nullable=True
    )

    image_original_name = db.Column(
        db.String(255),
        nullable=True
    )

    audio_filename = db.Column(
        db.String(255),
        nullable=True
    )

    audio_original_name = db.Column(
        db.String(255),
        nullable=True
    )

    audio_duration_ms = db.Column(
        db.Integer,
        nullable=True
    )

    video_filename = db.Column(
        db.String(255),
        nullable=True
    )

    video_original_name = db.Column(
        db.String(255),
        nullable=True
    )


    document_filename = db.Column(
        db.String(255),
        nullable=True
    )

    document_original_name = db.Column(
        db.String(255),
        nullable=True
    )

    document_size = db.Column(
        db.BigInteger,
        nullable=True
    )

    reply_to_message_id = db.Column(
        db.Integer,
        db.ForeignKey("messages.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )

    read_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    edited_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    deleted_for_sender_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    deleted_for_receiver_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    deleted_for_everyone_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    sender = db.relationship(
        "User",
        foreign_keys=[sender_id],
        backref="sent_messages"
    )

    receiver = db.relationship(
        "User",
        foreign_keys=[receiver_id],
        backref="received_messages"
    )

    reply_to_message = db.relationship(
        "Message",
        remote_side=[id],
        foreign_keys=[reply_to_message_id]
    )

    def __repr__(self):
        return f"<Message {self.id}: {self.sender_id} -> {self.receiver_id}>"


class MessageReaction(db.Model):
    __tablename__ = "message_reactions"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    message_id = db.Column(
        db.Integer,
        db.ForeignKey("messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    emoji = db.Column(
        db.String(32),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    message = db.relationship(
        "Message",
        backref=db.backref(
            "reactions",
            cascade="all, delete-orphan"
        )
    )

    user = db.relationship(
        "User",
        backref="message_reactions"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "message_id",
            "user_id",
            name="uq_message_reaction_user"
        ),
    )

    def __repr__(self):
        return (
            f"<MessageReaction {self.id}: "
            f"message={self.message_id}, "
            f"user={self.user_id}, "
            f"emoji={self.emoji}>"
        )

class ChatGroup(db.Model):
    __tablename__ = "chat_groups"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(100),
        nullable=False
    )

    profile_picture = db.Column(
        db.String(255),
        nullable=True
    )

    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    creator = db.relationship(
        "User",
        backref="created_groups"
    )

    def __repr__(self):
        return f"<ChatGroup {self.id}: {self.name}>"


class GroupMember(db.Model):
    __tablename__ = "group_members"

    id = db.Column(db.Integer, primary_key=True)

    group_id = db.Column(
        db.Integer,
        db.ForeignKey("chat_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="member"
    )

    joined_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    last_read_message_id = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0"
    )

    group = db.relationship(
        "ChatGroup",
        backref=db.backref(
            "members",
            cascade="all, delete-orphan"
        )
    )

    user = db.relationship(
        "User",
        backref="group_memberships"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "group_id",
            "user_id",
            name="uq_group_member"
        ),
    )


class GroupMessage(db.Model):
    __tablename__ = "group_messages"

    id = db.Column(db.Integer, primary_key=True)

    group_id = db.Column(
        db.Integer,
        db.ForeignKey("chat_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    is_forwarded = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.text("false")
    )

    content = db.Column(
        db.Text,
        nullable=False
    )

    message_type = db.Column(
        db.String(20),
        nullable=False,
        default="text"
    )

    audio_filename = db.Column(
        db.String(255),
        nullable=True
    )

    audio_original_name = db.Column(
        db.String(255),
        nullable=True
    )

    audio_duration_ms = db.Column(
        db.Integer,
        nullable=True
    )

    image_filename = db.Column(
        db.String(255),
        nullable=True
    )

    image_original_name = db.Column(
        db.String(255),
        nullable=True
    )

    video_filename = db.Column(
        db.String(255),
        nullable=True
    )

    video_original_name = db.Column(
        db.String(255),
        nullable=True
    )


    document_filename = db.Column(
        db.String(255),
        nullable=True
    )

    document_original_name = db.Column(
        db.String(255),
        nullable=True
    )

    document_size = db.Column(
        db.BigInteger,
        nullable=True
    )

    reply_to_message_id = db.Column(
        db.Integer,
        db.ForeignKey("group_messages.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    reply_to_message = db.relationship(
        "GroupMessage",
        remote_side="GroupMessage.id",
        foreign_keys=[reply_to_message_id]
    )

    group = db.relationship(
        "ChatGroup",
        backref=db.backref(
            "messages",
            cascade="all, delete-orphan"
        )
    )

    sender = db.relationship(
        "User",
        backref="group_messages"
    )


class GroupMessageReaction(db.Model):
    __tablename__ = "group_message_reactions"

    id = db.Column(db.Integer, primary_key=True)

    message_id = db.Column(
        db.Integer,
        db.ForeignKey("group_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    emoji = db.Column(
        db.String(32),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    message = db.relationship(
        "GroupMessage",
        backref=db.backref(
            "reactions",
            cascade="all, delete-orphan"
        )
    )

    user = db.relationship(
        "User",
        backref="group_message_reactions"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "message_id",
            "user_id",
            name="uq_group_message_reaction_user"
        ),
    )



# ============================================================
# 24-HOUR STATUS UPDATES
# ============================================================

class StatusUpdate(db.Model):
    __tablename__ = "status_updates"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    status_type = db.Column(
        db.String(20),
        nullable=False
    )

    privacy = db.Column(
        db.String(20),
        nullable=False,
        default="contacts",
        server_default="contacts"
    )

    content = db.Column(
        db.Text,
        nullable=True
    )

    media_filename = db.Column(
        db.String(255),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    expires_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
        + __import__("datetime").timedelta(hours=24),
        nullable=False,
        index=True
    )

    user = db.relationship(
        "User",
        backref="status_updates"
    )


class StatusView(db.Model):
    __tablename__ = "status_views"

    id = db.Column(db.Integer, primary_key=True)

    status_id = db.Column(
        db.Integer,
        db.ForeignKey("status_updates.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    viewer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    viewed_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "status_id",
            "viewer_id",
            name="uq_status_view"
        ),
    )

    viewer = db.relationship("User")

    status = db.relationship(
        "StatusUpdate",
        backref=db.backref(
            "views",
            cascade="all, delete-orphan"
        )
    )


class Contact(db.Model):
    __tablename__ = "contacts"

    id = db.Column(db.Integer, primary_key=True)

    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    contact_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "owner_id",
            "contact_user_id",
            name="uq_contact_owner_user"
        ),
        db.CheckConstraint(
            "owner_id != contact_user_id",
            name="ck_contact_not_self"
        ),
    )


class StatusAllowedViewer(db.Model):
    __tablename__ = "status_allowed_viewers"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    status_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "status_updates.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    __table_args__ = (
        db.UniqueConstraint(
            "status_id",
            "user_id",
            name="uq_status_allowed_viewer"
        ),
    )

    status = db.relationship(
        "StatusUpdate",
        backref=db.backref(
            "allowed_viewers",
            cascade="all, delete-orphan"
        )
    )

    user = db.relationship("User")


# ============================================================
# BLACK PILL CALL HISTORY
# ============================================================

class CallHistory(db.Model):
    __tablename__ = "call_history"

    id = db.Column(db.Integer, primary_key=True)

    call_id = db.Column(
        db.String(36),
        unique=True,
        nullable=False,
        index=True
    )

    caller_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    recipient_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    call_type = db.Column(
        db.String(10),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="ringing"
    )

    started_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    answered_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    ended_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    duration_seconds = db.Column(
        db.Integer,
        nullable=False,
        default=0
    )

    caller = db.relationship(
        "User",
        foreign_keys=[caller_id]
    )

    recipient = db.relationship(
        "User",
        foreign_keys=[recipient_id]
    )

    def __repr__(self):
        return (
            f"<CallHistory {self.call_id} "
            f"{self.caller_id} -> {self.recipient_id}>"
        )


# ========================================
# BLACK PILL REELS
# ========================================

class Reel(db.Model):
    __tablename__ = "reels"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    media_filename = db.Column(
        db.String(255),
        nullable=False
    )

    media_type = db.Column(
        db.String(10),
        nullable=False
    )

    __table_args__ = (
        db.CheckConstraint(
            "media_type IN ('image', 'video')",
            name="ck_reels_media_type"
        ),
    )

    caption = db.Column(
        db.String(1000),
        nullable=True
    )

    is_public = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default=db.text("true")
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    creator = db.relationship(
        "User",
        backref=db.backref(
            "reels",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    def __repr__(self):
        return f"<Reel {self.id} by user {self.user_id}>"



# BLACKPILL_REEL_VIEWS_V1
class ReelView(db.Model):
    """Record one unique viewer per Reel."""

    __tablename__ = "reel_views"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    reel_id = db.Column(
        db.Integer,
        db.ForeignKey("reels.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    viewed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "reel_id",
            "user_id",
            name="uq_reel_views_reel_user"
        ),
    )


class ReelLike(db.Model):
    """A user's like on a Reel."""

    __tablename__ = "reel_likes"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    reel_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "reels.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    emoji = db.Column(
        db.String(32),
        nullable=False,
        default="👍",
        server_default="👍"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "reel_id",
            "user_id",
            name="uq_reel_likes_reel_user"
        ),
    )

    reel = db.relationship(
        "Reel",
        backref=db.backref(
            "likes",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "reel_likes",
            lazy="dynamic",
            passive_deletes=True
        )
    )


# BLACKPILL_REEL_COMMENTS_V1
class ReelComment(db.Model):
    """A comment posted by a user on a Reel."""

    __tablename__ = "reel_comments"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    reel_id = db.Column(
        db.Integer,
        db.ForeignKey("reels.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    content = db.Column(
        db.String(1000),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "char_length(trim(content)) BETWEEN 1 AND 1000",
            name="ck_reel_comments_content_length"
        ),
    )

    reel = db.relationship(
        "Reel",
        backref=db.backref(
            "comments",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "reel_comments",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    def __repr__(self):
        return f"<ReelComment {self.id} on Reel {self.reel_id}>"


# BLACKPILL_MARKETPLACE_PRODUCT_V1
class MarketplaceProduct(db.Model):
    __tablename__ = "marketplace_products"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    seller_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    title = db.Column(
        db.String(150),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    price = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    category = db.Column(
        db.String(80),
        nullable=False
    )

    location = db.Column(
        db.String(150),
        nullable=False
    )

    image_filename = db.Column(
        db.String(255),
        nullable=True
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="available",
        server_default="available"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "price >= 0",
            name="ck_marketplace_products_price"
        ),
        db.CheckConstraint(
            "status IN ('available', 'sold', 'deleted')",
            name="ck_marketplace_products_status"
        ),
    )

    seller = db.relationship(
        "User",
        backref=db.backref(
            "marketplace_products",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    def __repr__(self):
        return (
            f"<MarketplaceProduct {self.id} "
            f"seller={self.seller_id}>"
        )


# ============================================================
# BLACKPILL_MARKETPLACE_FAVORITES_MODEL_V1
# ============================================================

class MarketplaceFavorite(db.Model):
    __tablename__ = "marketplace_favorites"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_products.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "product_id",
            name="uq_marketplace_favorite_user_product"
        ),
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "marketplace_favorites",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    product = db.relationship(
        "MarketplaceProduct",
        backref=db.backref(
            "favorites",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    def __repr__(self):
        return (
            f"<MarketplaceFavorite "
            f"user={self.user_id} "
            f"product={self.product_id}>"
        )


# ============================================================
# BLACKPILL_MARKETPLACE_CART_MODEL_V1
# ============================================================

class MarketplaceCartItem(db.Model):
    __tablename__ = "marketplace_cart_items"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_products.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    quantity = db.Column(
        db.Integer,
        nullable=False,
        default=1,
        server_default="1"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "product_id",
            name="uq_marketplace_cart_user_product"
        ),
        db.CheckConstraint(
            "quantity >= 1 AND quantity <= 99",
            name="ck_marketplace_cart_quantity"
        ),
    )

    user = db.relationship(
        "User",
        backref=db.backref(
            "marketplace_cart_items",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    product = db.relationship(
        "MarketplaceProduct",
        backref=db.backref(
            "cart_items",
            lazy="dynamic",
            passive_deletes=True
        )
    )

    def __repr__(self):
        return (
            f"<MarketplaceCartItem "
            f"user={self.user_id} "
            f"product={self.product_id} "
            f"quantity={self.quantity}>"
        )


# ============================================================
# BLACKPILL_MARKETPLACE_ORDERS_MODELS_V1
# ============================================================

class MarketplaceOrder(db.Model):
    __tablename__ = "marketplace_orders"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    buyer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    order_number = db.Column(
        db.String(50),
        unique=True,
        nullable=False,
        index=True
    )

    # BLACKPILL_CHECKOUT_IDEMPOTENCY_MODEL_V1
    idempotency_key = db.Column(
        db.String(64),
        nullable=True
    )


    total_amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        nullable=False,
        default="ZAR",
        server_default="ZAR"
    )

    payment_status = db.Column(
        db.String(20),
        nullable=False,
        default="unpaid",
        server_default="unpaid"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "buyer_id",
            "idempotency_key",
            name="uq_marketplace_orders_buyer_idempotency"
        ),
        db.CheckConstraint(
            "total_amount >= 0",
            name="ck_marketplace_orders_total"
        ),
        db.CheckConstraint(
            "payment_status IN ('unpaid', 'paid', 'refunded')",
            name="ck_marketplace_orders_payment_status"
        ),
    )

    buyer = db.relationship(
        "User",
        backref=db.backref(
            "marketplace_orders",
            lazy="dynamic"
        )
    )

    items = db.relationship(
        "MarketplaceOrderItem",
        back_populates="order",
        lazy="select",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return (
            f"<MarketplaceOrder {self.order_number} "
            f"buyer={self.buyer_id}>"
        )


class MarketplaceOrderItem(db.Model):
    __tablename__ = "marketplace_order_items"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    order_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_orders.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_products.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    seller_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    product_title = db.Column(
        db.String(150),
        nullable=False
    )

    unit_price = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        nullable=False
    )

    subtotal = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending",
        server_default="pending"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "unit_price >= 0",
            name="ck_marketplace_order_items_price"
        ),
        db.CheckConstraint(
            "quantity >= 1 AND quantity <= 99",
            name="ck_marketplace_order_items_quantity"
        ),
        db.CheckConstraint(
            "subtotal >= 0",
            name="ck_marketplace_order_items_subtotal"
        ),
        db.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'completed')",
            name="ck_marketplace_order_items_status"
        ),
    )

    order = db.relationship(
        "MarketplaceOrder",
        back_populates="items"
    )

    product = db.relationship(
        "MarketplaceProduct"
    )

    seller = db.relationship(
        "User"
    )

    def __repr__(self):
        return (
            f"<MarketplaceOrderItem {self.id} "
            f"order={self.order_id} "
            f"seller={self.seller_id}>"
        )


# ============================================================
# BLACKPILL_MARKETPLACE_REVIEWS_MODEL_V1
# ============================================================

class MarketplaceReview(db.Model):
    """Customer review linked to a completed Marketplace order item."""

    __tablename__ = "marketplace_reviews"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    order_item_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_order_items.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        unique=True,
        index=True
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_products.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    seller_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    buyer_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    product_rating = db.Column(
        db.Integer,
        nullable=False
    )

    seller_rating = db.Column(
        db.Integer,
        nullable=False
    )

    comment = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "product_rating BETWEEN 1 AND 5",
            name="ck_marketplace_reviews_product_rating"
        ),
        db.CheckConstraint(
            "seller_rating BETWEEN 1 AND 5",
            name="ck_marketplace_reviews_seller_rating"
        ),
        db.CheckConstraint(
            "buyer_id <> seller_id",
            name="ck_marketplace_reviews_distinct_users"
        ),
    )

    order_item = db.relationship(
        "MarketplaceOrderItem"
    )

    product = db.relationship(
        "MarketplaceProduct"
    )

    seller = db.relationship(
        "User",
        foreign_keys=[seller_id]
    )

    buyer = db.relationship(
        "User",
        foreign_keys=[buyer_id]
    )

    def __repr__(self):
        return (
            f"<MarketplaceReview {self.id} "
            f"product={self.product_id} "
            f"buyer={self.buyer_id}>"
        )


# ============================================================
# BLACKPILL_SELLER_PAYOUT_MODELS_V1
# ============================================================

class MarketplaceSellerPayout(db.Model):
    __tablename__ = "marketplace_seller_payouts"

    id = db.Column(db.Integer, primary_key=True)

    seller_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        nullable=False,
        default="ZAR",
        server_default="ZAR"
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="requested",
        server_default="requested",
        index=True
    )

    request_reference = db.Column(
        db.String(64),
        nullable=False,
        unique=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    reviewed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    paid_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    reviewed_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True
    )

    payment_reference = db.Column(
        db.String(150),
        nullable=True,
        unique=True
    )

    rejection_reason = db.Column(
        db.Text,
        nullable=True
    )

    __table_args__ = (
        db.CheckConstraint(
            "amount > 0",
            name="ck_marketplace_seller_payout_amount"
        ),
        db.CheckConstraint(
            "currency = 'ZAR'",
            name="ck_marketplace_seller_payout_currency"
        ),
        db.CheckConstraint(
            "status IN ('requested', 'approved', 'rejected', 'paid')",
            name="ck_marketplace_seller_payout_status"
        ),
    )

    seller = db.relationship(
        "User",
        foreign_keys=[seller_id]
    )

    reviewer = db.relationship(
        "User",
        foreign_keys=[reviewed_by]
    )

    items = db.relationship(
        "MarketplaceSellerPayoutItem",
        back_populates="payout",
        lazy="select"
    )


class MarketplaceSellerPayoutItem(db.Model):
    __tablename__ = "marketplace_seller_payout_items"

    id = db.Column(db.Integer, primary_key=True)

    payout_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_seller_payouts.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    order_item_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_order_items.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    reservation_status = db.Column(
        db.String(20),
        nullable=False,
        default="reserved",
        server_default="reserved"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "amount > 0",
            name="ck_marketplace_seller_payout_item_amount"
        ),
        db.CheckConstraint(
            "reservation_status IN ('reserved', 'released', 'settled')",
            name="ck_marketplace_seller_payout_item_reservation"
        ),
        db.UniqueConstraint(
            "payout_id",
            "order_item_id",
            name="uq_marketplace_seller_payout_order_item"
        ),
        db.Index(
            "uq_marketplace_seller_payout_active_order_item",
            "order_item_id",
            unique=True,
            postgresql_where=db.text(
                "reservation_status IN ('reserved', 'settled')"
            )
        ),
    )

    payout = db.relationship(
        "MarketplaceSellerPayout",
        back_populates="items"
    )

    order_item = db.relationship(
        "MarketplaceOrderItem"
    )


# ============================================================
# BLACKPILL_MARKETPLACE_PAYMENT_FOUNDATION_MODELS_V1
# Marketplace payment and refund audit records.
#
# IMPORTANT:
# These models do not authorize payment collection,
# payment verification, refunds, or seller withdrawals.
# ============================================================

class MarketplacePaymentTransaction(db.Model):

    # CANDY_PAYSTACK_INITIALIZATION_MODEL_V1
    initialization_status = db.Column(
        db.String(20),
        nullable=False,
        default="not_started",
        server_default="not_started",
    )

    authorization_url = db.Column(
        db.Text,
        nullable=True,
    )

    initialized_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    __tablename__ = "marketplace_payment_transactions"

    id = db.Column(db.Integer, primary_key=True)

    order_id = db.Column(
        db.Integer,
        db.ForeignKey("marketplace_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    buyer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    provider = db.Column(
        db.String(40),
        nullable=False
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        nullable=False,
        default="ZAR",
        server_default="ZAR"
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending",
        server_default="pending",
        index=True
    )

    transaction_reference = db.Column(
        db.String(100),
        nullable=False,
        unique=True
    )

    provider_reference = db.Column(
        db.String(150),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    verified_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    __table_args__ = (
        db.CheckConstraint(
            "amount > 0",
            name="ck_marketplace_payment_amount"
        ),
        db.CheckConstraint(
            "currency = 'ZAR'",
            name="ck_marketplace_payment_currency"
        ),
        db.CheckConstraint(
            "status IN ('pending', 'successful', 'failed', 'cancelled')",
            name="ck_marketplace_payment_status"
        ),
        db.UniqueConstraint(
            "provider",
            "provider_reference",
            name="uq_marketplace_payment_provider_reference"
        ),
        db.Index(
            "uq_marketplace_payment_pending_order_provider",
            "order_id",
            "provider",
            unique=True,
            postgresql_where=db.text("status = 'pending'")
        ),
        db.Index(
            "uq_marketplace_payment_successful_order",
            "order_id",
            unique=True,
            postgresql_where=db.text("status = 'successful'")
        ),
    )

    order = db.relationship(
        "MarketplaceOrder"
    )

    buyer = db.relationship(
        "User"
    )


class MarketplacePaymentRefund(db.Model):
    __tablename__ = "marketplace_payment_refunds"

    id = db.Column(db.Integer, primary_key=True)

    payment_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_payment_transactions.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    currency = db.Column(
        db.String(3),
        nullable=False,
        default="ZAR",
        server_default="ZAR"
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="requested",
        server_default="requested",
        index=True
    )

    refund_reference = db.Column(
        db.String(100),
        nullable=False,
        unique=True
    )

    provider_reference = db.Column(
        db.String(150),
        nullable=True
    )

    reason = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    __table_args__ = (
        db.CheckConstraint(
            "amount > 0",
            name="ck_marketplace_refund_amount"
        ),
        db.CheckConstraint(
            "currency = 'ZAR'",
            name="ck_marketplace_refund_currency"
        ),
        db.CheckConstraint(
            "status IN ('requested', 'processing', 'completed', 'failed')",
            name="ck_marketplace_refund_status"
        ),
    )

    payment = db.relationship(
        "MarketplacePaymentTransaction",
        backref=db.backref(
            "refunds",
            lazy="select"
        )
    )

# ============================================================
# BLACKPILL_MARKETPLACE_FULFILLMENT_MODELS_V1
# ============================================================

class MarketplaceFulfillment(db.Model):
    """
    Fulfillment arrangement for a seller-specific group
    of marketplace order items.
    """

    __tablename__ = "marketplace_fulfillments"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    order_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_orders.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    seller_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    method = db.Column(
        db.String(30),
        nullable=False
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="pending",
        server_default="pending"
    )

    pickup_location = db.Column(
        db.String(255),
        nullable=True
    )

    delivery_address = db.Column(
        db.String(500),
        nullable=True
    )

    delivery_fee = db.Column(
        db.Numeric(12, 2),
        nullable=False,
        default=0,
        server_default="0"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "method IN ("
            "'seller_delivery', "
            "'instant_delivery', "
            "'delivery_bidding', "
            "'collection'"
            ")",
            name="ck_marketplace_fulfillment_method"
        ),
        db.CheckConstraint(
            "status IN ("
            "'pending', "
            "'searching', "
            "'accepted', "
            "'preparing', "
            "'ready_for_collection', "
            "'collected', "
            "'in_transit', "
            "'delivered', "
            "'cancelled'"
            ")",
            name="ck_marketplace_fulfillment_status"
        ),
        db.CheckConstraint(
            "delivery_fee >= 0",
            name="ck_marketplace_fulfillment_fee"
        ),
    )

    order = db.relationship(
        "MarketplaceOrder"
    )

    seller = db.relationship(
        "User"
    )

    items = db.relationship(
        "MarketplaceFulfillmentItem",
        back_populates="fulfillment",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return (
            f"<MarketplaceFulfillment {self.id} "
            f"method={self.method} status={self.status}>"
        )


class MarketplaceFulfillmentItem(db.Model):
    """
    Associates an order item with its fulfillment group.
    """

    __tablename__ = "marketplace_fulfillment_items"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    fulfillment_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_fulfillments.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    order_item_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_order_items.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        unique=True,
        index=True
    )

    fulfillment = db.relationship(
        "MarketplaceFulfillment",
        back_populates="items"
    )

    order_item = db.relationship(
        "MarketplaceOrderItem"
    )

    def __repr__(self):
        return (
            f"<MarketplaceFulfillmentItem {self.id} "
            f"order_item={self.order_item_id}>"
        )



# BLACKPILL_DELIVERY_INFRASTRUCTURE_MODELS_V1


class MarketplaceDriver(db.Model):
    """
    Registered independent marketplace delivery driver.

    Registration does not automatically authorize dispatch.
    """

    __tablename__ = "marketplace_drivers"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True
    )

    vehicle_type = db.Column(
        db.String(30),
        nullable=False
    )

    vehicle_registration = db.Column(
        db.String(30),
        nullable=True
    )

    verification_status = db.Column(
        db.String(20),
        nullable=False,
        default="pending",
        server_default="pending"
    )

    is_available = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default="false"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "vehicle_type IN ("
            "'motorcycle', "
            "'car', "
            "'bakkie', "
            "'van', "
            "'truck', "
            "'bicycle'"
            ")",
            name="ck_marketplace_driver_vehicle_type"
        ),
        db.CheckConstraint(
            "verification_status IN ("
            "'pending', "
            "'approved', "
            "'rejected', "
            "'suspended'"
            ")",
            name="ck_marketplace_driver_verification"
        ),
    )

    user = db.relationship("User")

    def __repr__(self):
        return (
            f"<MarketplaceDriver {self.id} "
            f"verification={self.verification_status}>"
        )


class MarketplaceDeliveryAssignment(db.Model):
    """
    Delivery assignment for an existing fulfillment.

    Supports independent drivers, seller delivery,
    and third-party couriers.

    This model does not dispatch drivers or book couriers.
    """

    __tablename__ = "marketplace_delivery_assignments"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    fulfillment_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_fulfillments.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        unique=True,
        index=True
    )

    provider_type = db.Column(
        db.String(30),
        nullable=False
    )

    driver_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_drivers.id",
            ondelete="RESTRICT"
        ),
        nullable=True,
        index=True
    )

    courier_name = db.Column(
        db.String(150),
        nullable=True
    )

    tracking_number = db.Column(
        db.String(150),
        nullable=True
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="pending",
        server_default="pending"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "provider_type IN ("
            "'independent_driver', "
            "'third_party_courier', "
            "'seller'"
            ")",
            name="ck_marketplace_delivery_provider"
        ),
        db.CheckConstraint(
            "status IN ("
            "'pending', "
            "'accepted', "
            "'picked_up', "
            "'in_transit', "
            "'delivered', "
            "'cancelled'"
            ")",
            name="ck_marketplace_delivery_assignment_status"
        ),
        db.CheckConstraint(
            "("
            "provider_type = 'independent_driver' "
            "AND driver_id IS NOT NULL "
            "AND courier_name IS NULL"
            ") OR ("
            "provider_type = 'third_party_courier' "
            "AND driver_id IS NULL "
            "AND courier_name IS NOT NULL "
            "AND length(trim(courier_name)) > 0"
            ") OR ("
            "provider_type = 'seller' "
            "AND driver_id IS NULL "
            "AND courier_name IS NULL"
            ")",
            name="ck_marketplace_delivery_provider_details"
        ),
    )

    fulfillment = db.relationship(
        "MarketplaceFulfillment"
    )

    driver = db.relationship(
        "MarketplaceDriver"
    )

    events = db.relationship(
        "MarketplaceDeliveryEvent",
        back_populates="assignment",
        order_by="MarketplaceDeliveryEvent.created_at"
    )

    def __repr__(self):
        return (
            f"<MarketplaceDeliveryAssignment {self.id} "
            f"provider={self.provider_type} "
            f"status={self.status}>"
        )


class MarketplaceDeliveryEvent(db.Model):
    """
    Audit trail of delivery status changes.

    Events must be created by authorized application logic.
    """

    __tablename__ = "marketplace_delivery_events"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_delivery_assignments.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    actor_user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        index=True
    )

    status = db.Column(
        db.String(30),
        nullable=False
    )

    note = db.Column(
        db.String(500),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.CheckConstraint(
            "status IN ("
            "'pending', "
            "'accepted', "
            "'picked_up', "
            "'in_transit', "
            "'delivered', "
            "'cancelled'"
            ")",
            name="ck_marketplace_delivery_event_status"
        ),
    )

    assignment = db.relationship(
        "MarketplaceDeliveryAssignment",
        back_populates="events"
    )

    actor = db.relationship("User")

    def __repr__(self):
        return (
            f"<MarketplaceDeliveryEvent {self.id} "
            f"status={self.status}>"
        )



# BLACKPILL_MARKETPLACE_ADMIN_MODEL_V1


class MarketplaceAdmin(db.Model):
    """
    Explicit marketplace administrator authorization.

    Records must be provisioned through a trusted,
    controlled administrative process.

    Public registration must never create these records.
    """

    __tablename__ = "marketplace_admins"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="RESTRICT"
        ),
        nullable=False,
        unique=True,
        index=True
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default="true"
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship(
        "User"
    )

    def __repr__(self):
        return (
            f"<MarketplaceAdmin {self.id} "
            f"active={self.is_active}>"
        )


# BLACKPILL_DELIVERY_VERIFICATION_MODEL_V1

class MarketplaceDeliveryVerification(db.Model):
    """
    Secure confirmation-code verification for deliveries.

    Each delivery assignment has at most one verification
    record.

    Verification codes must be generated securely and
    stored only as keyed hashes by the API layer.
    """

    __tablename__ = "marketplace_delivery_verifications"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    assignment_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_delivery_assignments.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        unique=True,
        index=True
    )

    code_hash = db.Column(
        db.String(128),
        nullable=False
    )

    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False
    )

    attempt_count = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0"
    )

    # BLACKPILL_DELIVERY_GENERATION_COUNTER_V1
    generation_count = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0"
    )


    max_attempts = db.Column(
        db.Integer,
        nullable=False,
        default=5,
        server_default="5"
    )

    verified_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now()
    )

    assignment = db.relationship(
        "MarketplaceDeliveryAssignment",
        backref=db.backref(
            "delivery_verification",
            uselist=False
        )
    )

    __table_args__ = (
        db.CheckConstraint(
            "attempt_count >= 0",
            name="ck_marketplace_delivery_verification_attempts"
        ),
        db.CheckConstraint(
            "max_attempts > 0",
            name="ck_marketplace_delivery_verification_max_attempts"
        ),
        db.CheckConstraint(
            "attempt_count <= max_attempts",
            name="ck_marketplace_delivery_verification_attempt_limit"
        ),
    )

    def __repr__(self):
        return (
            f"<MarketplaceDeliveryVerification "
            f"{self.id} assignment={self.assignment_id}>"
        )


# ============================================================
# CANDY_PAYSTACK_RECONCILIATION_AUDIT_MODEL_V1
# Administrator payment reconciliation audit history.
# ============================================================

class MarketplacePaymentReconciliationAudit(db.Model):
    """
    Record administrator-initiated payment reconciliation.

    Records are intended to be append-only.

    This model does not authorize payment confirmation.
    """

    __tablename__ = (
        "marketplace_payment_reconciliation_audits"
    )

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    payment_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_payment_transactions.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    administrator_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "users.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )

    action = db.Column(
        db.String(40),
        nullable=False,
        default="reconcile",
        server_default="reconcile",
    )

    outcome = db.Column(
        db.String(40),
        nullable=False,
    )

    previous_status = db.Column(
        db.String(20),
        nullable=False,
    )

    resulting_status = db.Column(
        db.String(20),
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.Index(
            "ix_marketplace_reconciliation_payment_id",
            "payment_id",
        ),
        db.Index(
            "ix_marketplace_reconciliation_administrator_id",
            "administrator_id",
        ),
        db.CheckConstraint(
            "action = 'reconcile'",
            name="ck_marketplace_reconciliation_action",
        ),
        db.CheckConstraint(
            "outcome IN ("
            "'confirmed', "
            "'already_successful', "
            "'unresolved', "
            "'requires_review', "
            "'rejected', "
            "'error'"
            ")",
            name="ck_marketplace_reconciliation_outcome",
        ),
        db.CheckConstraint(
            "previous_status IN ("
            "'pending', "
            "'successful', "
            "'failed', "
            "'cancelled'"
            ")",
            name="ck_marketplace_reconciliation_previous_status",
        ),
        db.CheckConstraint(
            "resulting_status IN ("
            "'pending', "
            "'successful', "
            "'failed', "
            "'cancelled'"
            ")",
            name="ck_marketplace_reconciliation_resulting_status",
        ),
    )

    payment = db.relationship(
        "MarketplacePaymentTransaction",
    )

    administrator = db.relationship(
        "User",
    )

# ============================================================
# CANDY_ADMIN_RBAC_MODELS_V1
# Administrator Role-Based Access Control
# ============================================================


class MarketplaceAdminRole(db.Model):
    """
    Named administrator role.

    Roles do not automatically grant administrator identity.
    """

    __tablename__ = "marketplace_admin_roles"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    name = db.Column(
        db.String(80),
        nullable=False,
        unique=True,
    )

    description = db.Column(
        db.Text,
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_marketplace_admin_role_name",
        ),
    )


class MarketplaceAdminPermission(db.Model):
    """
    Individual administrator permission.

    Examples:
        drivers.view
        drivers.approve
        deliveries.assign
        payments.reconcile
    """

    __tablename__ = "marketplace_admin_permissions"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    name = db.Column(
        db.String(120),
        nullable=False,
        unique=True,
    )

    description = db.Column(
        db.Text,
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_marketplace_admin_permission_name",
        ),
    )


class MarketplaceAdminRolePermission(db.Model):
    """
    Permission assigned to an administrator role.
    """

    __tablename__ = "marketplace_admin_role_permissions"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    role_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_admin_roles.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    permission_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_admin_permissions.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    role = db.relationship(
        "MarketplaceAdminRole",
    )

    permission = db.relationship(
        "MarketplaceAdminPermission",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "role_id",
            "permission_id",
            name="uq_marketplace_admin_role_permission",
        ),
        db.Index(
            "ix_marketplace_admin_role_permissions_role",
            "role_id",
        ),
        db.Index(
            "ix_marketplace_admin_role_permissions_permission",
            "permission_id",
        ),
    )


class MarketplaceAdminRoleAssignment(db.Model):
    """
    Assign an administrator role to an existing
    MarketplaceAdmin record.

    Public registration must never create assignments.
    """

    __tablename__ = "marketplace_admin_role_assignments"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    admin_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_admins.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    role_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "marketplace_admin_roles.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    admin = db.relationship(
        "MarketplaceAdmin",
    )

    role = db.relationship(
        "MarketplaceAdminRole",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "admin_id",
            "role_id",
            name="uq_marketplace_admin_role_assignment",
        ),
        db.Index(
            "ix_marketplace_admin_role_assignments_admin",
            "admin_id",
        ),
        db.Index(
            "ix_marketplace_admin_role_assignments_role",
            "role_id",
        ),
    )
