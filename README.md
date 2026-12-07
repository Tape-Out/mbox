<div align="center">

<h1>mbox</h1>

<a href="https://github.com/Tape-Out/xrspec"><img alt="spec" src="https://img.shields.io/badge/spec-v0.3-2E3440?style=flat-square"></a>
<img alt="lang" src="https://img.shields.io/badge/lang-BSV-4C6A92?style=flat-square">
<img alt="bus" src="https://img.shields.io/badge/bus-flat-5E81AC?style=flat-square">
<a href="LICENSE-MIT"><img alt="MIT" src="https://img.shields.io/badge/MIT-5E81AC?style=flat-square"></a>
<a href="LICENSE-APACHE"><img alt="Apache-2.0" src="https://img.shields.io/badge/Apache--2.0-6D8CB5?style=flat-square"></a>
<a href="LICENSE-MULAN"><img alt="MulanPSL-2.0" src="https://img.shields.io/badge/MulanPSL--2.0-8FC6D6?style=flat-square"></a>

<sub>Doorbell interrupts, hardware spinlocks, optional message FIFO and Hsiao SECDED ECC.</sub>

</div>

<hr>

<h3>Configuration</h3>

<div align="center">
<table>
<tr><th align="center" valign="middle"><small>Knob</small></th><th align="center" valign="middle"><small>Default</small></th><th align="center" valign="middle"><small>Type / Domain</small></th><th align="center" valign="middle"><small>Description</small></th></tr>
<tr><td align="center" valign="middle"><small><code>harts</code></small></td><td align="center" valign="middle"><small><code>2</code></small></td><td align="center" valign="middle"><small><code>[1, 8]</code></small></td><td align="center" valign="middle"><small>Parameter harts</small></td></tr>
<tr><td align="center" valign="middle"><small><code>locks</code></small></td><td align="center" valign="middle"><small><code>32</code></small></td><td align="center" valign="middle"><small><code>[1, 128]</code></small></td><td align="center" valign="middle"><small>Parameter locks</small></td></tr>
<tr><td align="center" valign="middle"><small><code>spinlock</code></small></td><td align="center" valign="middle"><small><code>True</code></small></td><td align="center" valign="middle"><small><code>bool</code></small></td><td align="center" valign="middle"><small>Feature toggle spinlock</small></td></tr>
<tr><td align="center" valign="middle"><small><code>fifo</code></small></td><td align="center" valign="middle"><small><code>False</code></small></td><td align="center" valign="middle"><small><code>bool</code></small></td><td align="center" valign="middle"><small>Feature toggle fifo</small></td></tr>
<tr><td align="center" valign="middle"><small><code>ecc</code></small></td><td align="center" valign="middle"><small><code>False</code></small></td><td align="center" valign="middle"><small><code>bool</code></small></td><td align="center" valign="middle"><small>Feature toggle ecc</small></td></tr>
</table>
</div>

<details>
<summary><sub>Register Map</sub></summary>

<br />

<div align="center">
<table>
<tr><th align="center" valign="middle"><small>Offset</small></th><th align="center" valign="middle"><small>Register</small></th><th align="center" valign="middle"><small>Description</small></th></tr>
<tr><td align="center" valign="middle"><small><code>0x000</code></small></td><td align="center" valign="middle"><small><code>doorbell</code></small></td><td align="center" valign="middle"><small>ring a doorbell, one per hart</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x0F4</code></small></td><td align="center" valign="middle"><small><code>arch_id</code></small></td><td align="center" valign="middle"><small>architecture identifier</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x0F8</code></small></td><td align="center" valign="middle"><small><code>cap</code></small></td><td align="center" valign="middle"><small>hardware capability mask</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x0FC</code></small></td><td align="center" valign="middle"><small><code>version</code></small></td><td align="center" valign="middle"><small>IP version</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x100</code></small></td><td align="center" valign="middle"><small><code>dstat</code></small></td><td align="center" valign="middle"><small>doorbell pending, write one to clear</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x104</code></small></td><td align="center" valign="middle"><small><code>irq_en</code></small></td><td align="center" valign="middle"><small>doorbell interrupt enable mask</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x108</code></small></td><td align="center" valign="middle"><small><code>irq_set</code></small></td><td align="center" valign="middle"><small>write one to set doorbell pending bits</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x200</code></small></td><td align="center" valign="middle"><small><code>lock</code></small></td><td align="center" valign="middle"><small>hardware spinlock, read acquires</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x400</code></small></td><td align="center" valign="middle"><small><code>msg_tx</code></small></td><td align="center" valign="middle"><small>push message word to FIFO</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x404</code></small></td><td align="center" valign="middle"><small><code>msg_rx</code></small></td><td align="center" valign="middle"><small>pop message word from FIFO</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x408</code></small></td><td align="center" valign="middle"><small><code>msg_sts</code></small></td><td align="center" valign="middle"><small>message FIFO status</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x410</code></small></td><td align="center" valign="middle"><small><code>ecc_sts</code></small></td><td align="center" valign="middle"><small>ECC error status, write one to clear</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x414</code></small></td><td align="center" valign="middle"><small><code>ecc_inj</code></small></td><td align="center" valign="middle"><small>ECC error injection mask (bit 0 single-bit, bit 1 double-bit)</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x418</code></small></td><td align="center" valign="middle"><small><code>ecc_wdata</code></small></td><td align="center" valign="middle"><small>write 32-bit word into Hsiao ECC-protected register</small></td></tr>
<tr><td align="center" valign="middle"><small><code>0x41C</code></small></td><td align="center" valign="middle"><small><code>ecc_rdata</code></small></td><td align="center" valign="middle"><small>read Hsiao ECC-decoded word and update ECC status</small></td></tr>
</table>
</div>

</details>

<hr>

<h3>Usage</h3>

```console
$ ran lint mbox
$ ran test mbox
$ ran export mbox -f rdl
```

<hr>

<h3>License</h3>

Licensed under [MIT](LICENSE-MIT), [Apache-2.0](LICENSE-APACHE), or [MulanPSL-2.0](LICENSE-MULAN).
