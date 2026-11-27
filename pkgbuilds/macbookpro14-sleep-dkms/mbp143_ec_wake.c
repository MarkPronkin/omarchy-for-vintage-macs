// SPDX-License-Identifier: GPL-2.0
// Apply the MacBookPro14,3 lid-wake fix from omacom/omarchy-pkgs#3393.
#include <linux/acpi.h>
#include <linux/dmi.h>
#include <linux/module.h>

static int __init mbp143_ec_wake_init(void)
{
	if (!dmi_match(DMI_SYS_VENDOR, "Apple Inc.") ||
	    !dmi_match(DMI_PRODUCT_NAME, "MacBookPro14,3"))
		return -ENODEV;

	/* Lid open arrives through the boot EC. The helper uses that EC's GPE
	 * and honors acpi.ec_no_wakeup.
	 */
	acpi_ec_mark_gpe_for_wake();
	return 0;
}
module_init(mbp143_ec_wake_init);

MODULE_DESCRIPTION("Enable embedded-controller lid wake for MacBookPro14,3 s2idle");
MODULE_LICENSE("GPL");
