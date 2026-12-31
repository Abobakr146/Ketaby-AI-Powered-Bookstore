"""GraphQL API for the protected PDF reader.

Mutations and queries here require the normal session cookie + CSRF flow.
Binary PDF bytes are served separately by apps.library.views using the ticket
issued by `readerSession`.
"""

import graphene
from graphql import GraphQLError

from apps.catalog.models import Book, DigitalAsset
from apps.library.reader import (
    ReaderAccessDenied,
    issue_reader_ticket,
    reader_enabled,
)
from apps.library.services.access import (
    can_read_asset,
    continue_reading_rows,
    library_entries,
    reader_access_summary,
    select_reader_asset,
)
from apps.reading.models import Bookmark, ReadingProgress
from apps.reading.services import (
    InvalidReadingData,
    create_bookmark,
    delete_bookmark,
    save_reading_progress,
)

from .catalog.types import BookType, ReaderAccessType  # noqa: F401


def _error(message, code):
    raise GraphQLError(message, extensions={"code": code})


def _require_user(info, message="Sign in to use the reader."):
    user = getattr(info.context, "user", None)
    if (
        not user
        or not getattr(user, "is_authenticated", False)
        or not getattr(user, "is_active", False)
    ):
        _error(message, "UNAUTHENTICATED")
    return user


def _require_enabled():
    if not reader_enabled():
        _error("The PDF reader is not available.", "READER_DISABLED")


class ReaderBookType(graphene.ObjectType):
    id = graphene.UUID(required=True)
    title = graphene.String(required=True)
    slug = graphene.String(required=True)


class ReaderAssetType(graphene.ObjectType):
    id = graphene.UUID(required=True)
    format = graphene.String(required=True)
    version_label = graphene.String(required=True)
    size_bytes = graphene.Int(required=True)
    mime_type = graphene.String(required=True)


class ReaderPermissionsType(graphene.ObjectType):
    can_read = graphene.Boolean(required=True)
    can_download = graphene.Boolean(required=True)


class ReaderProgressType(graphene.ObjectType):
    asset_id = graphene.UUID(required=True)
    page = graphene.Int(required=True)
    offset_ratio = graphene.Float()
    progress_bps = graphene.Int(required=True)
    last_read_at = graphene.DateTime(required=True)


class ReaderBookmarkType(graphene.ObjectType):
    id = graphene.UUID(required=True)
    asset_id = graphene.UUID(required=True)
    page = graphene.Int(required=True)
    offset_ratio = graphene.Float()
    label = graphene.String()
    created_at = graphene.DateTime(required=True)


class ReaderLocatorInput(graphene.InputObjectType):
    page = graphene.Int(required=True)
    offset_ratio = graphene.Float()


def progress_payload(progress):
    if progress is None:
        return None
    locator = progress.locator or {}
    return ReaderProgressType(
        asset_id=progress.asset_id,
        page=locator.get("page", 1),
        offset_ratio=locator.get("offsetRatio"),
        progress_bps=progress.progress_bps,
        last_read_at=progress.last_read_at,
    )


def bookmark_payload(bookmark):
    locator = bookmark.locator or {}
    return ReaderBookmarkType(
        id=bookmark.pk,
        asset_id=bookmark.asset_id,
        page=locator.get("page", 1),
        offset_ratio=locator.get("offsetRatio"),
        label=bookmark.label,
        created_at=bookmark.created_at,
    )


def attach_reader_access(books, user):
    """Attach a batched `readerAccess` summary to a list of Book instances."""
    books = list(books)
    if not books:
        return books
    summary = reader_access_summary(user, [book.pk for book in books])
    for book in books:
        book._reader_access_cache = summary
    return books


class ReaderSession(graphene.Mutation):
    ticket = graphene.String(required=True)
    expires_at = graphene.DateTime(required=True)
    book = graphene.Field(ReaderBookType, required=True)
    asset = graphene.Field(ReaderAssetType, required=True)
    permissions = graphene.Field(ReaderPermissionsType, required=True)
    progress = graphene.Field(ReaderProgressType)
    bookmarks = graphene.List(ReaderBookmarkType, required=True)

    class Arguments:
        book_id = graphene.UUID(required=True)
        asset_id = graphene.UUID()

    @staticmethod
    def mutate(root, info, book_id, asset_id=None):
        _require_enabled()
        user = _require_user(info)
        book = Book.objects.filter(pk=book_id).first()
        if book is None:
            _error("Book not found.", "BOOK_NOT_FOUND")
        entitlement, asset = select_reader_asset(user, book, asset_id)
        if asset is None or entitlement is None:
            _error("You do not have access to read this book.", "READER_ACCESS_DENIED")
        try:
            ticket, expires_at = issue_reader_ticket(user, entitlement, asset)
        except ReaderAccessDenied:
            _error("Your reading access has expired.", "READER_ACCESS_DENIED")

        progress = ReadingProgress.objects.filter(user=user, asset=asset).first()
        bookmarks = list(
            Bookmark.objects.filter(user=user, asset=asset).order_by(
                "-created_at", "-id"
            )
        )
        return ReaderSession(
            ticket=ticket,
            expires_at=expires_at,
            book=ReaderBookType(id=book.pk, title=book.title, slug=book.slug),
            asset=ReaderAssetType(
                id=asset.pk,
                format=asset.format,
                version_label=asset.version_label,
                size_bytes=asset.size_bytes,
                mime_type=asset.mime_type,
            ),
            permissions=ReaderPermissionsType(can_read=True, can_download=False),
            progress=progress_payload(progress),
            bookmarks=[bookmark_payload(b) for b in bookmarks],
        )


class SetReadingProgress(graphene.Mutation):
    progress = graphene.Field(ReaderProgressType, required=True)

    class Arguments:
        asset_id = graphene.UUID(required=True)
        locator = ReaderLocatorInput(required=True)
        progress_bps = graphene.Int(required=True)

    @staticmethod
    def mutate(root, info, asset_id, locator, progress_bps):
        _require_enabled()
        user = _require_user(info)
        asset = (
            DigitalAsset.objects.filter(
                pk=asset_id, format=DigitalAsset.Format.PDF
            )
            .select_related("book")
            .first()
        )
        if asset is None:
            _error("Asset not found.", "ASSET_NOT_AVAILABLE")
        if can_read_asset(user, asset) is None:
            _error("You no longer have access to this book.", "READER_ACCESS_DENIED")
        try:
            saved = save_reading_progress(user, asset, locator, progress_bps)
        except InvalidReadingData as exc:
            _error(str(exc), "INVALID_READING_PROGRESS")
        return SetReadingProgress(progress=progress_payload(saved))


class CreateBookmark(graphene.Mutation):
    bookmark = graphene.Field(ReaderBookmarkType, required=True)

    class Arguments:
        asset_id = graphene.UUID(required=True)
        locator = ReaderLocatorInput(required=True)
        label = graphene.String()

    @staticmethod
    def mutate(root, info, asset_id, locator, label=None):
        _require_enabled()
        user = _require_user(info)
        asset = (
            DigitalAsset.objects.filter(
                pk=asset_id, format=DigitalAsset.Format.PDF
            )
            .select_related("book")
            .first()
        )
        if asset is None:
            _error("Asset not found.", "ASSET_NOT_AVAILABLE")
        if can_read_asset(user, asset) is None:
            _error("You no longer have access to this book.", "READER_ACCESS_DENIED")
        try:
            bookmark = create_bookmark(user, asset, locator, label or "")
        except InvalidReadingData as exc:
            _error(str(exc), "INVALID_BOOKMARK")
        return CreateBookmark(bookmark=bookmark_payload(bookmark))


class DeleteBookmark(graphene.Mutation):
    ok = graphene.Boolean(required=True)

    class Arguments:
        id = graphene.UUID(required=True)

    @staticmethod
    def mutate(root, info, id):
        _require_enabled()
        user = _require_user(info)
        if not delete_bookmark(user, id):
            _error("Bookmark not found.", "BOOKMARK_NOT_FOUND")
        return DeleteBookmark(ok=True)


class ReaderLibraryEntryType(graphene.ObjectType):
    book = graphene.Field(BookType, required=True)
    # Null when the ebook is owned but its PDF asset has not been registered yet.
    asset_id = graphene.UUID()
    progress = graphene.Field(ReaderProgressType)


class ReaderQueries:
    my_bookmarks = graphene.List(
        ReaderBookmarkType,
        book_id=graphene.UUID(required=True),
        asset_id=graphene.UUID(),
    )
    continue_reading = graphene.List(
        ReaderLibraryEntryType, limit=graphene.Int(default_value=8)
    )
    my_library = graphene.List(
        ReaderLibraryEntryType, limit=graphene.Int(default_value=100)
    )

    @staticmethod
    def resolve_my_bookmarks(root, info, book_id, asset_id=None):
        _require_enabled()
        user = _require_user(info)
        qs = Bookmark.objects.filter(user=user, book_id=book_id)
        if asset_id is not None:
            qs = qs.filter(asset_id=asset_id)
        return [bookmark_payload(b) for b in qs.order_by("-created_at", "-id")]

    @staticmethod
    def _optional_user(info):
        context_user = getattr(info.context, "user", None)
        if (
            not context_user
            or not getattr(context_user, "is_authenticated", False)
            or not getattr(context_user, "is_active", False)
        ):
            return None
        return context_user

    @classmethod
    def resolve_continue_reading(cls, root, info, limit=8):
        _require_enabled()
        context_user = cls._optional_user(info)
        if context_user is None:
            return []
        rows = continue_reading_rows(context_user, limit=limit)
        return [
            ReaderLibraryEntryType(
                book=book,
                asset_id=progress.asset_id,
                progress=progress_payload(progress),
            )
            for book, progress in rows
        ]

    @classmethod
    def resolve_my_library(cls, root, info, limit=100):
        _require_enabled()
        context_user = cls._optional_user(info)
        if context_user is None:
            return []
        rows = library_entries(context_user, limit=limit)
        return [
            ReaderLibraryEntryType(
                book=row["book"],
                asset_id=row["asset_id"],
                progress=progress_payload(row["progress"]),
            )
            for row in rows
        ]


class ReaderMutations:
    reader_session = ReaderSession.Field()
    reading_progress_set = SetReadingProgress.Field()
    bookmark_create = CreateBookmark.Field()
    bookmark_delete = DeleteBookmark.Field()
