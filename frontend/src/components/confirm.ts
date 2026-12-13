import { ElMessageBox } from 'element-plus';

export function confirmAction(
  message: string,
  title: string,
  options: { confirmButtonText?: string; cancelButtonText?: string; type?: 'warning' | 'info' | 'error' } = {},
) {
  return ElMessageBox.confirm(message, title, {
    confirmButtonText: options.confirmButtonText || '确认',
    cancelButtonText: options.cancelButtonText || '取消',
    type: options.type || 'warning',
    customClass: 'cas-confirm',
    closeOnClickModal: false,
    closeOnPressEscape: false,
    distinguishCancelAndClose: true,
  });
}
