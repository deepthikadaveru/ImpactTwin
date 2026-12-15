#!/usr/bin/perl
use strict;
use warnings;
use IO::Select;
use IO::Socket::INET;
use JSON::PP qw(encode_json decode_json);
use Time::HiRes qw(clock_gettime CLOCK_MONOTONIC sleep);

# Both endpoints run in the fixed R1–R2 lab namespaces. These addresses and
# the port are deliberately local to the named Containerlab topology.
my ($source, $receiver, $port) = ('10.0.12.1', '10.0.12.2', 45127);
my ($size, $tx_window, $rx_window) = (1000, 2, 3);
sub now { return clock_gettime(CLOCK_MONOTONIC); }

sub use_paired_profile {
    my ($src, $dst, $udp_port, $bytes, $duration) = @_;
    die "Invalid paired UDP profile" unless defined($duration)
        && $src =~ /^10\.255\.0\.[1-5]$/ && $dst =~ /^10\.255\.0\.[1-5]$/ && $src ne $dst
        && $udp_port =~ /^\d+$/ && $udp_port >= 45130 && $udp_port <= 45137
        && $bytes =~ /^\d+$/ && $bytes >= 64 && $bytes <= 1400
        && $duration =~ /^\d+$/ && $duration >= 1 && $duration <= 10;
    ($source, $receiver, $port, $size, $tx_window, $rx_window) =
        ($src, $dst, $udp_port, $bytes, $duration, $duration + 1);
}

my ($mode, @args) = @ARGV;
if ($mode eq 'receive') {
    my ($token, @profile) = @args;
    use_paired_profile(@profile) if @profile;
    my $sock = IO::Socket::INET->new(LocalAddr => $receiver, LocalPort => $port, Proto => 'udp')
        or die "Receiver bind: $!";
    $| = 1;
    my $start = now();
    print "ready\n";
    my $select = IO::Select->new($sock);
    my %unique;
    while ((my $remaining = $start + $rx_window - now()) > 0) {
        next unless $select->can_read($remaining);
        my $payload;
        my $peer = $sock->recv($payload, $size + 1);
        next unless defined($peer) && length($payload) == $size;
        my ($received_token, $sequence) = unpack('NN', $payload);
        $unique{$sequence} = 1 if $received_token == $token && $sequence < 400_000;
    }
    my $packets = scalar(keys %unique);
    my $elapsed = now() - $start;
    print encode_json({receiver_packets => $packets, receiver_payload_bytes => $packets * $size,
                       receiver_window_seconds => $elapsed, receiver_goodput_bps => $packets * $size * 8 / $elapsed}), "\n";
} elsif ($mode eq 'send') {
    my ($token, $bps, @profile) = @args;
    use_paired_profile(@profile) if @profile;
    die "Unsupported sender rate" unless $bps =~ /^[1-9]\d*$/ && $bps <= 20_000_000
        && (@profile || $bps == 1_000_000 || $bps == 8_000_000);
    my $sock = IO::Socket::INET->new(LocalAddr => $source, PeerAddr => $receiver, PeerPort => $port, Proto => 'udp')
        or die "Sender bind: $!";
    my $period = $size * 8 / $bps;
    my ($start, $packets) = (now(), 0);
    my $body = 'x' x ($size - 8);
    for (my $seq = 0; $seq < $tx_window / $period; ++$seq) {
        my $remaining = $start + $seq * $period - now();
        sleep($remaining) if $remaining > 0;
        last if now() >= $start + $tx_window;
        my $bytes = $sock->send(pack('NN', $token, $seq) . $body);
        die "UDP send failed: $!" unless defined($bytes) && $bytes == $size;
        ++$packets;
    }
    print encode_json({sender_packets => $packets, sender_payload_bytes => $packets * $size,
                       sender_window_seconds => now() - $start}), "\n";
} elsif ($mode eq 'run' || $mode eq 'paired') {
    my ($src_pid, $dst_pid, $bps, @profile) = @args;
    if ($mode eq 'paired') { use_paired_profile(@profile); }
    else { die "Unexpected probe options" if @profile; }
    die "Invalid namespace target" unless $src_pid =~ /^[1-9]\d*$/ && $dst_pid =~ /^[1-9]\d*$/ && $src_pid != $dst_pid;
    die "Unsupported rate" unless $bps =~ /^[1-9]\d*$/ && $bps <= 20_000_000
        && ($mode eq 'paired' || $bps == 1_000_000 || $bps == 8_000_000);
    my $token = int(rand(2**32));
    open my $rx, '-|', '/usr/bin/nsenter', '-t', $dst_pid, '-n', '--', $^X, $0, 'receive', $token, @profile
        or die "Start receiver: $!";
    die "Receiver did not start" unless (<$rx> // '') eq "ready\n";
    open my $tx, '-|', '/usr/bin/nsenter', '-t', $src_pid, '-n', '--', $^X, $0, 'send', $token, $bps, @profile
        or die "Start sender: $!";
    my $sent = <$tx>;
    close $tx or die "Sender failed";
    my $received = <$rx>;
    close $rx or die "Receiver failed";
    my $origin = decode_json($sent);
    my $delivery = decode_json($received);
    die "Invalid packet accounting" unless $origin->{sender_packets} > 0 && $delivery->{receiver_packets} <= $origin->{sender_packets};
    print encode_json({%$origin, %$delivery, offered_bps => 0 + $bps, payload_bytes_per_packet => $size,
                       protocol => 'UDP', source => $source, receiver => $receiver, port => $port,
                       datagram_loss_rate => 1 - $delivery->{receiver_packets}/$origin->{sender_packets}}), "\n";
} else {
    die "Unknown probe mode";
}
