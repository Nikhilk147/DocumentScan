# from django.contrib import admin
# from accounts.models import User
# from django.db.models import Count
# from .models import Organization,AuditLog,Invitation
#
# class OrgUserInline(admin.TabularInline):
#     model = User
#     fk_name = "organization"
#     fields = ("email","name","organization","ord_role","is_active")
#     readonly_fields = fields
#     extra = 0
#     can_delete = False
#     show_change_link = True
#
#     def has_add_permission(self, request, obj):
#         return False
#
# @admin.register(Organization)
# class OrganizationAdmin(admin.ModelAdmin):
#     list_display = ("name,","slug","member_count","monthly_scan_quota","is_active",
#                     "created_at")
#     list_filter = ("is_active",)
#     search_fields = ("name","slug")
#     prepopulated_fields = {"slug":("name",)}
#     inlines = [OrgUserInline]
#
#     def get_queryset(self, request):
#         return super().get_queryset(request).annotate(_members=Count('users'))
#
#     @admin.display(description="Accounts",ordering="_members")
#     def member_count(self,obj):
#         return obj._members
#
# @admin.register(Invitation)
# class InvitationAdmin(admin.ModelAdmin):
#     list_display = ("email","organization","org_role","invited_by","expires_at","accepted_at")
#     list_filter = ("organization",)
#     readonly_filter = ("token_hash","created_at")
#
#
# @admin.register(AuditLog)
# class AuditLogAdmin(admin.ModelAdmin):
#     list_display = ("created_at","organization","actor_id","action","target_type","target_id")
#     list_filter = ("organization","action")
#     search_fields = ("actor__email","action")
#     date_hierarchy = "created_at"
#
#     def has_add_permission(self,request):
#         return False
#
#     def has_change_permission(self, request, obj=None):
#         return False
#
#     def has_delete_permission(self, request, obj=None):
#         return False