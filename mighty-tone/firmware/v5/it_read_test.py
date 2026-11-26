"""Does a MEM_READ hook break IT-conditional loads? cmp r0,#1; it eq; ldreq r1,[r2]; ldrne r3,[r2] variants."""
from unicorn import *
from unicorn.arm_const import *
from keystone import *  # may be missing
