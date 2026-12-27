# A power cut can leave the data partition with errors that need an answer, and
# nobody is there to give one.
CMDLINE:append = " fsck.repair=yes"
