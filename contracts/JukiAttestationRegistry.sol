// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Minimal subset of ERC-20 the registry needs. A burnable token
/// exposes `burnFrom`; the registry never custodies tokens itself.
interface IJukiToken {
    function burnFrom(address account, uint256 amount) external;
    function allowance(address owner, address spender) external view returns (uint256);
}

/// @title JukiAttestationRegistry
/// @notice An on-chain, re-checkable record of juki verdicts.
///
/// A juki attestation is a deterministic document (see juki/attest.py): anyone
/// who scans the same pack with the same juki version computes the same
/// `attestationId`, `packDigest`, and `verdictDigest`. This contract records
/// that triple on-chain so a verdict published by one party can be verified by
/// anyone else — recompute locally, then read the chain and compare.
///
/// Utility of the $JUKI token: writing an attestation **burns** a fixed amount
/// of $JUKI. The token is the rail that pays for a permanent, public verdict;
/// supply falls as the registry is used. There is no staking and no custody —
/// the fee is burned outright via the token's `burnFrom`, which the publisher
/// authorizes with a prior `approve`.
///
/// Nothing here mints, transfers to a treasury, or lets the owner move user
/// funds. The only token movement is an irreversible burn the caller opted into.
contract JukiAttestationRegistry {
    /// @dev An attestation as recorded on-chain. `attestationId` is the primary
    /// key; `packDigest` and `verdictDigest` let a verifier confirm which bytes
    /// were scanned and what juki concluded.
    struct Attestation {
        address attester;      // who published it
        bytes32 packDigest;    // SHA-256 of the scanned pack files
        bytes32 verdictDigest; // SHA-256 of the canonical verdict
        uint32 mismatchCount;  // mismatches juki found (0 == clean)
        uint64 timestamp;      // block time of recording
        string toolVersion;    // the juki version that produced it
    }

    IJukiToken public immutable token;

    /// @notice $JUKI burned per attestation. Fixed at deploy; see `setFee`.
    uint256 public attestFee;

    address public owner;

    /// @notice attestationId => recorded attestation (attester == 0 if unset).
    mapping(bytes32 => Attestation) public attestations;

    /// @notice Latest attestationId recorded for a given packDigest, so a
    /// consumer can look up "the current verdict for these bytes".
    mapping(bytes32 => bytes32) public latestForPack;

    uint256 public totalAttestations;
    uint256 public totalBurned;

    event Attested(
        bytes32 indexed attestationId,
        bytes32 indexed packDigest,
        bytes32 verdictDigest,
        address indexed attester,
        uint32 mismatchCount,
        uint256 burned,
        string toolVersion
    );
    event FeeChanged(uint256 oldFee, uint256 newFee);
    event OwnerChanged(address indexed oldOwner, address indexed newOwner);

    error AlreadyAttested(bytes32 attestationId);
    error InsufficientAllowance(uint256 have, uint256 need);
    error NotOwner();
    error ZeroToken();

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    constructor(address token_, uint256 attestFee_) {
        if (token_ == address(0)) revert ZeroToken();
        token = IJukiToken(token_);
        attestFee = attestFee_;
        owner = msg.sender;
        emit OwnerChanged(address(0), msg.sender);
        emit FeeChanged(0, attestFee_);
    }

    /// @notice Record an attestation, burning `attestFee` of $JUKI from the
    /// caller. The caller must `approve` the registry for at least `attestFee`
    /// first. Reverts if this exact `attestationId` was already recorded — an
    /// attestation is immutable, re-publishing the same verdict is a no-op by
    /// design.
    /// @param attestationId the juki attestation id (binds version+pack+verdict)
    /// @param packDigest SHA-256 of the scanned pack files
    /// @param verdictDigest SHA-256 of the canonical verdict
    /// @param mismatchCount mismatches juki found
    /// @param toolVersion the juki version string
    function attest(
        bytes32 attestationId,
        bytes32 packDigest,
        bytes32 verdictDigest,
        uint32 mismatchCount,
        string calldata toolVersion
    ) external {
        if (attestations[attestationId].attester != address(0)) {
            revert AlreadyAttested(attestationId);
        }

        uint256 fee = attestFee;
        if (fee > 0) {
            uint256 allowed = token.allowance(msg.sender, address(this));
            if (allowed < fee) revert InsufficientAllowance(allowed, fee);
            token.burnFrom(msg.sender, fee);
            totalBurned += fee;
        }

        attestations[attestationId] = Attestation({
            attester: msg.sender,
            packDigest: packDigest,
            verdictDigest: verdictDigest,
            mismatchCount: mismatchCount,
            timestamp: uint64(block.timestamp),
            toolVersion: toolVersion
        });
        latestForPack[packDigest] = attestationId;
        totalAttestations += 1;

        emit Attested(
            attestationId,
            packDigest,
            verdictDigest,
            msg.sender,
            mismatchCount,
            fee,
            toolVersion
        );
    }

    /// @notice True if this attestation id has been recorded on-chain.
    function isAttested(bytes32 attestationId) external view returns (bool) {
        return attestations[attestationId].attester != address(0);
    }

    function setFee(uint256 newFee) external onlyOwner {
        emit FeeChanged(attestFee, newFee);
        attestFee = newFee;
    }

    function transferOwnership(address newOwner) external onlyOwner {
        emit OwnerChanged(owner, newOwner);
        owner = newOwner;
    }
}
