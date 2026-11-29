echo "Apply the Apple S3X NVMe deep-sleep rule on the 12-inch 2016 MacBook"
if omarchy-hw-apple-input macbook91; then
  source "$OMARCHY_PATH/install/hardware/apple/fix-suspend-nvme.sh"
fi
