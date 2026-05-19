from django.contrib.auth.mixins import AccessMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


class RolePermissionMixin(AccessMixin, UserPassesTestMixin):
    allowed_roles = ()

    def has_role_permission(self, user):
        if not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        return user.role in self.allowed_roles

    def test_func(self):
        return self.has_role_permission(self.request.user)

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied('You do not have permission to access this area.')
        return super().handle_no_permission()


class EmployeeViewPermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'hr_executive',
        'hr_verifier',
        'payroll_executive',
        'accounts_manager',
        'field_officer',
    )


class EmployeeManagePermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'hr_executive',
        'hr_verifier',
    )


class EmployeeDocumentPermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'hr_executive',
        'hr_verifier',
        'payroll_executive',
        'accounts_manager',
    )


class AttendancePermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'hr_executive',
        'hr_verifier',
        'field_officer',
    )


class PayrollPermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'payroll_executive',
        'accounts_manager',
        'hr_verifier',
    )


class InvoicePermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'accounts_manager',
    )

    def has_role_permission(self, user):
        return super().has_role_permission(user) or bool(
            user.is_authenticated and getattr(user, 'can_manage_invoices', False)
        )


class OperationsPermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'accounts_manager',
        'hr_executive',
        'hr_verifier',
    )


class OrganizationManagePermissionMixin(RolePermissionMixin):
    allowed_roles = (
        'super_admin',
        'hr_executive',
        'accounts_manager',
    )
