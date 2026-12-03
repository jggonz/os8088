# Ethernet driver

`ETHER.DRV` connects the machine to a network, and through it to the
internet. It drives an Ethernet card and carries the network protocols
programs need, so the Browser, Telnet, the FTP Server, The Wire and
WireChat can reach other computers.

![The Drivers page on a machine with no network card: Ethernet is unticked and says No hardware found.](shot:ether-drv-row)

## What is inside it

- The drivers for four kinds of network card, of which it keeps only the
  one it finds in memory:
  - a **Novell NE1000** or **NE2000**, or a card compatible with one;
  - a **3Com EtherLink II** (3c503);
  - a **3Com EtherLink III** (3c509 or 3c509B);
  - a **Realtek RTL8139** in a PCI slot, on a 386 or better.

  The first three work in an 8-bit slot, so an XT can use any of them.
- Everything that turns the card into a connection: getting an address from
  the network automatically, looking up names such as `os8088.com`, and the
  connections programs open.
- The Control Panel's **Ethernet** page and the **Ethernet Setup** window.

Secure `https://` pages are beyond what this machine can work out in
reasonable time, so the Browser refuses them by name. A helper program on a
modern computer can fetch them for it.

## Why it is on the system disk

Few machines of the period had a network card, and the driver is the
largest one: up to 40K of memory while loaded, the driver and the buffers
its connections and card use. So it stays on the system disk until you
tick it.

## Turning it on

Open the **Control Panel**, choose **Drivers**, and tick **Ethernet**. The
driver loads, looks for the card and asks the network for an address. Close
the Control Panel to load it at every start.

With no address set, the driver looks for a PCI card first, then an
EtherLink III, which answers wherever its own setup program put it, then an
EtherLink II at its eight jumper positions, and last an NE1000 or NE2000.

The **Ports** button on the same page sets where the driver looks for the
card. **Auto** tries the usual addresses, 240h to 360h; pick one with the
arrows if two cards could be confused. A chosen address is asked for an
EtherLink II or an NE1000/NE2000 and nothing else. The choice applies at the
next start. The Sound driver's page describes the Ports view with a picture.

The Drivers page also lists **PCI Ethernet**. It loads this same driver,
so tick one or the other.

## The Ethernet page

Once the driver is loaded, an **Ethernet** page appears in the Control
Panel's list. It names the card before anything else, so a missing address
cannot be mistaken for a missing card:

| Line | What it shows |
|---|---|
| **Card** | **Ne1000**, **Ne2000**, **3c503** or **3c509**, and where it was found; **RTL8139** alone, with no address |
| **Id** | The card's own hardware address |
| **Addr** | The machine's network address, or **none** |
| **Router** | The router everything outside the local network goes through |
| **Name** | The name server that looks up names |
| **Dhcp** | **Asking**, **Bound** once an address was handed out, **No server** if nothing answered, or **Manual** |
| **Rx** and **Tx** | How many packets came in and went out |

Three buttons sit under it:

- **Renew** asks the network for an address again. It is greyed when the
  address is set by hand.
- **Set Up** opens the Ethernet Setup window.
- **Buf** shows how much memory each connection has for data in transit:
  **Buf 1K**, **Buf 4K** or **Buf 8K**, or **Buf --** if there was not
  enough. Clicking it steps through automatic, 1K, 4K and 8K. Bigger is
  faster. It is greyed while a program has a connection open. A card whose
  own receive buffer is small caps it: an NE1000, an EtherLink II or an
  RTL8139 gives at most 4K, an EtherLink III 1K.

## Setting the address by hand

A network with no server to hand out addresses, or a cable straight to one
other PC, needs the address typed in. In **Ethernet Setup**, choose
**Manual** and fill in **Address** and **Subnet**; **Router** and **Name**
may stay empty when there is none. **Ok** uses the new address at once, and
a mistyped field is named on the window's message line, such as
**Address?**. **Automatic** goes back to asking the network.

The address and the Buf choice are kept in a small file, `ETHER.CFG`, on
the disk the machine started from, written when you close the Control
Panel.

## Without a network card

The box stays clear with **No hardware found** under it, and the Ethernet
page does not appear. Programs that need the network say so when they try
to connect. Click the box again to stop the machine trying at each start.

## Good to know

- In an emulator, give the machine an NE2000 card (QEMU's `ne2k_isa`), an
  RTL8139 (QEMU's `rtl8139`), or in 86Box any of the four.
- The EtherLink II is used through its I/O ports; the card's shared-memory
  jumper can be left as it is. Its thin and thick connectors are tried in
  turn until one carries a signal.
- The parallel link (os88net) gives Telnet and the Browser a second way out,
  through a DOS PC on a cable.
- The small system for 128KB machines loads no drivers and leaves it off.
