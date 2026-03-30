"""Self-Healing Agent for AutoOpt - tries strategies until a valid optimized version is found."""


def try_strategies(strategy_list, apply_function):
    """
    Try each strategy until one succeeds.

    Args:
        strategy_list: List of strategies (from Architect Agent).
        apply_function: function(strategy) -> (success, output_file)
            success: True if optimization + validation succeeded
            output_file: path to optimized file

    Returns:
        Best output file if success, None if all strategies fail.
    """
    for strategy in strategy_list:
        print(f"Trying strategy: {strategy}")

        try:
            success, output_file = apply_function(strategy)

            if success:
                print(f"Success with: {strategy}")
                return output_file

        except Exception as e:
            print(f"Strategy failed: {strategy} | Error: {e}")

    print("All strategies failed. Using original.")
    return None


if __name__ == "__main__":
    print("Healing Agent ready")
