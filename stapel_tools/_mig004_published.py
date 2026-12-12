"""Published fleet migrations that predate the db_default form of MIG004.

Every entry is a NOT NULL ``AddField`` with a Python-only ``default=`` that
a ``stapel-*`` library had already published when MIG004 began to require
``db_default``. Editing them changes no database that applied them, so
MIG004 does not report them and a library needs no configuration to stay
green on its own history.

Not reporting is not the same as safe. Each listed column still has no
database default: a process running a release older than the column (a
rollback, or a laggard during a deploy) fails every INSERT into that table
with NotNullViolation. The fix is forward: an ``AlterField`` that adds
``db_default`` with the same value, which also makes the entry moot.

The list names exact (app label, migration, model.field) triples, never a
whole app or a migration-number range: a migration written after this list
is not in it, and is graded in full. Nothing is ever added to it. A library
fixes a live case forward (an ``AlterField`` that adds ``db_default``) instead.
Projects and private repos record their history with
``stapel-migration-lint --write-baseline`` (``[tool.stapel.migration_lint]``
in pyproject.toml) instead of here.

Produced by running the linter over each library's newest published tag:
159 findings there, plus notifications 0015 ``notificationlog.reason``,
which had already been fixed forward (0.34.1) when the list was taken.
"""

#: {app_label: {migration_name: frozenset({"model.field", ...})}}
PUBLISHED_BEFORE_DB_DEFAULT: dict = {
    # stapel-analytics
    "analytics": {
        "0005_userattribution_history": frozenset({
            "userattribution.history",
        }),
        "0006_conversionupload_order_consent": frozenset({
            "conversionupload.ad_personalization",
            "conversionupload.ad_user_data",
            "conversionupload.order_id",
        }),
    },
    # stapel-auth
    "authentication": {
        "0007_add_audit_log_passkeys_suspicious_session": frozenset({
            "usersession.is_suspicious",
        }),
        "0008_add_device_type_details_to_session": frozenset({
            "usersession.device_type",
        }),
        "0009_add_access_jti_to_session": frozenset({
            "usersession.access_jti",
        }),
        "0028_signupattribution_landing_ref": frozenset({
            "signupattribution.landing_ref",
        }),
    },
    # stapel-billing
    "billing": {
        "0004_erasure_pseudonyms": frozenset({
            "subscription.user_pseudonym",
            "wallet.user_pseudonym",
        }),
        "0005_credit_debt_and_idempotency_index": frozenset({
            "transaction.idempotency_key",
        }),
        "0007_subscription_cancel_at_period_end": frozenset({
            "subscription.cancel_at_period_end",
        }),
        "0009_provider_time_and_comp_periods": frozenset({
            "stripewebhookevent.ignored_stale",
        }),
    },
    # stapel-categories
    "categories": {
        "0002_category_is_test_feature_is_test": frozenset({
            "category.is_test",
            "feature.is_test",
        }),
        "0003_feature_rules_form_metadata_category_external_id": frozenset({
            "category.external_id",
            "feature.description",
            "feature.example",
            "feature.group",
            "feature.hints",
            "feature.rules",
        }),
        "0004_category_external_source": frozenset({
            "category.external_source",
        }),
        "0005_feature_visibility": frozenset({
            "feature.visibility",
        }),
        "0006_category_children_as": frozenset({
            "category.children_as",
            "category.children_as_derived",
        }),
        "0007_category_children_axis_label": frozenset({
            "category.children_axis_label",
        }),
        "0009_feature_axis_role": frozenset({
            "feature.axis_role",
            "feature.axis_role_derived",
        }),
        "0011_category_links_and_expansion": frozenset({
            "category.children_axis_tag",
            "category.children_expand_by",
        }),
    },
    # stapel-cdn
    "cdn": {
        "0002_image_variants_meta": frozenset({
            "image.variants_meta",
        }),
        "0007_media_render_metadata": frozenset({
            "audio.meta_reason",
            "audio.preview_b64",
            "image.meta_reason",
            "image.preview_b64",
            "video.has_poster",
            "video.meta_reason",
            "video.preview_b64",
        }),
        "0011_image_site_key": frozenset({
            "image.site_key",
        }),
    },
    # stapel-chat
    "chat": {
        "0002_realtime_tombstone_attachments": frozenset({
            "conversationparticipant.last_delivered_seq",
            "message.client_msg_id",
            "message.rev_seq",
        }),
        "0004_subject_and_direct_key": frozenset({
            "conversation.subject_key",
            "conversation.subject_type",
        }),
        "0009_rooms": frozenset({
            "conversation.membership",
            "conversation.room_key",
            "conversation.title",
        }),
        "0010_room_topics": frozenset({
            "conversation.description",
            "conversation.pinned",
            "conversation.state",
        }),
        "0011_message_moderation": frozenset({
            "message.hide_reason",
            "message.hide_source",
        }),
    },
    # stapel-delivery
    "delivery": {
        "0002_intent_release_reason": frozenset({
            "deliveryintent.release_reason",
        }),
    },
    # stapel-docs
    "docs": {
        "0002_uploadsession_checksum_uploadsession_expires_at": frozenset({
            "uploadsession.checksum",
        }),
    },
    # stapel-gdpr
    "gdpr": {
        "0003_single_use_tokens_and_owner_receipts": frozenset({
            "accountclosurerequest.completeness_waived",
            "accountclosurerequest.registry_version",
            "accountdeletionpart.kind",
            "accountdeletionpart.receipt_id",
            "dataexportrequest.is_partial",
            "dataexportrequest.missing_services",
            "reregistrationhash.scheme",
        }),
        "0005_erasure_idempotency_key": frozenset({
            "erasurerequest.idempotency_key",
        }),
    },
    # stapel-listings
    "listings": {
        "0002_listing_countable_stock_quantity": frozenset({
            "listing.countable",
        }),
        "0007_listing_view_count_listingview": frozenset({
            "listing.view_count",
        }),
    },
    # stapel-moderation
    "moderation": {
        "0002_report_evidence": frozenset({
            "report.evidence",
        }),
        "0004_case_rescreen_recovery": frozenset({
            "case.rescreen_attempts",
        }),
        "0005_case_dead_letter": frozenset({
            "case.last_error",
            "case.last_error_class",
        }),
    },
    # stapel-notifications
    "notifications": {
        "0002_add_auto_detected_language": frozenset({
            "usernotificationsettings.auto_detected_language",
        }),
        "0003_add_sms_preferences": frozenset({
            "usernotificationsettings.sms_messages",
            "usernotificationsettings.sms_system",
        }),
        "0004_usercontact_is_active": frozenset({
            "usercontact.is_active",
        }),
        "0007_telegram_channel": frozenset({
            "usercontact.telegram_chat_id",
            "usernotificationsettings.telegram_messages",
            "usernotificationsettings.telegram_system",
        }),
        "0008_usernotificationsettings_channel_preferences": frozenset({
            "usernotificationsettings.channel_preferences",
        }),
        "0015_categories_inbox_quiet_hours": frozenset({
            "notificationlog.reason",
        }),
    },
    # stapel-orders
    "orders": {
        "0002_checkout_seams": frozenset({
            "cartline.attrs",
        }),
        "0004_order_address_from_delivery": frozenset({
            "order.address_from_delivery",
        }),
    },
    # stapel-posts
    "posts": {
        "0002_publication_audience_assignment": frozenset({
            "post.assignee_id",
            "post.audience",
            "post.category",
            "post.client_key",
            "post.important",
            "poststatechange.axis",
        }),
    },
    # stapel-profiles
    "profiles": {
        "0003_add_display_name": frozenset({
            "profile.display_name",
        }),
        "0004_add_settings_fields": frozenset({
            "profile.auto_translate_content",
            "profile.essential_cookies_accepted",
            "profile.use_device_language",
        }),
        "0006_add_location_display_names": frozenset({
            "profile.location_display_name_broad",
            "profile.location_display_name_narrow",
        }),
        "0007_add_initial_setup_passed": frozenset({
            "profile.initial_setup_passed",
        }),
        "0008_add_language_is_active": frozenset({
            "language.is_active",
        }),
        "0010_add_notification_prefs": frozenset({
            "profile.email_messages",
            "profile.email_system",
            "profile.push_messages",
            "profile.push_system",
        }),
        "0011_add_auto_detected_language": frozenset({
            "profile.auto_detected_language",
        }),
        "0012_add_rating_fields": frozenset({
            "profile.rating_count",
        }),
        "0016_field_constructor_alpha_cut": frozenset({
            "profile.avatar_source",
        }),
        "0017_profile_display_name_profile_theme": frozenset({
            "profile.display_name",
            "profile.theme",
        }),
    },
    # stapel-promotions
    "promotions": {
        "0002_actor_id": frozenset({
            "redemption.actor_id",
            "redemptionattempt.actor_id",
        }),
    },
    # stapel-recordings
    "recordings": {
        "0004_recording_workflow_state": frozenset({
            "recording.workflow_state",
        }),
    },
    # stapel-recordings
    "recordings_vector": {
        "0002_segment_embedding_scheme": frozenset({
            "segmentembedding.chunk_index",
            "segmentembedding.scheme",
            "segmentembedding.span",
            "segmentembedding.text",
        }),
    },
    # stapel-reviews
    "reviews": {
        "0002_review_owner_key": frozenset({
            "review.owner_key",
        }),
    },
    # stapel-shop
    "shop": {
        "0002_rename_aggregate_columns_to_owner_names": frozenset({
            "listingreviewsummary.avg",
            "listingreviewsummary.count",
        }),
    },
    # stapel-auth
    "stapel_auth_oauth_server": {
        "0007_activity_overflow_trimmed": frozenset({
            "connection.activity_trimmed",
        }),
    },
    # stapel-core
    "stapel_taskstore": {
        "0002_task_retry_and_dedupe": frozenset({
            "taskrecord.dedupe_key",
            "taskrecord.failure_reason",
        }),
        "0003_taskrecord_checkpoints": frozenset({
            "taskrecord.checkpoints",
        }),
    },
    # stapel-translate
    "translate": {
        "0002_add_revision_to_translation": frozenset({
            "translationentry.deleted",
            "translationentry.revision",
        }),
        "0003_replace_verified_with_per_language": frozenset({
            "translationentry.de_verified",
            "translationentry.en_verified",
            "translationentry.es_verified",
            "translationentry.fr_verified",
            "translationentry.it_verified",
            "translationentry.pt_verified",
            "translationentry.ru_verified",
        }),
        "0004_add_languages": frozenset({
            "translationentry.ar_verified",
            "translationentry.he_verified",
            "translationentry.hi_verified",
            "translationentry.hu_verified",
            "translationentry.ja_verified",
            "translationentry.ko_verified",
            "translationentry.lb_verified",
            "translationentry.pl_verified",
            "translationentry.sh_verified",
            "translationentry.tr_verified",
            "translationentry.uk_verified",
            "translationentry.zh_verified",
        }),
        "0005_add_llm_translated": frozenset({
            "translationentry.llm_translated",
        }),
        "0007_translationentry_comment": frozenset({
            "translationentry.comment",
        }),
        "0012_add_serbian_croatian": frozenset({
            "translationentry.hr_verified",
            "translationentry.sr_verified",
        }),
        "0013_add_translator_comment_and_refs": frozenset({
            "translationentry.refs",
            "translationentry.translator_comment",
        }),
        "0015_authorizedtranslator_allowed_languages_and_more": frozenset({
            "authorizedtranslator.allowed_languages",
            "authorizedtranslator.name",
        }),
        "0020_figmaapikey_hashed_keys": frozenset({
            "figmaapikey.key_hash",
            "figmaapikey.prefix",
        }),
    },
    # stapel-core
    "users": {
        "0006_user_staff_roles": frozenset({
            "user.staff_roles",
        }),
        "0009_org_program_wave0": frozenset({
            "user.mfa_enrollment_required",
            "user.password_change_required",
        }),
    },
    # stapel-vocabularies
    "vocabularies": {
        "0002_popularity_band": frozenset({
            "term.popularity",
        }),
        "0003_term_extra": frozenset({
            "term.extra",
        }),
    },
    # stapel-workspaces
    "workspaces": {
        "0004_member_provision_and_suspension": frozenset({
            "workspacemember.provisioned",
            "workspacemember.suspension_reason",
        }),
        "0005_member_invitation_display_name_hint": frozenset({
            "workspaceinvitation.display_name_hint",
            "workspacemember.display_name_hint",
        }),
        "0006_member_is_preferred": frozenset({
            "workspacemember.is_preferred",
        }),
        "0012_provision_saga_and_login_grant": frozenset({
            "workspaceinvitation.login_grant_count",
        }),
        "0014_membership_entry": frozenset({
            "workspaceinvitation.payload",
            "workspaceinvitation.phone",
        }),
    },
}
